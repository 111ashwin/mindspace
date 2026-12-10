import os,uuid
from datetime import timedelta
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from sqlalchemy import select,delete
from app.core.security import current
from app.core.permissions import require,ROLES,assign,roles_for,permissions_for
from app.db.session import db,Record
from app.db.business import Assessment,Wallet,Ledger,Payment,Subscription,Usage,Audit
from app.db.repository import rows,out,update,get,add
from app.services.business import now,lock,wallet,move,plan
from app.services.plans import get_plan, list_plans
router=APIRouter()
class Answers(BaseModel): mood:int=Field(ge=1,le=5); rest:int=Field(ge=1,le=5); connection:int=Field(ge=1,le=5)
@router.get('/wellness/questionnaire')
def questionnaire():return {'version':1,'questions':['mood','rest','connection'],'scale':[1,5],'clinical':False}
@router.post('/wellness/results')
def assess(p:Answers,u=Depends(current),s=Depends(db)):
    score=sum(p.model_dump().values());r=Assessment(user_id=u.id,answers=p.model_dump(),score=score,created_at=now().isoformat());s.add(r);s.commit();return {'id':r.id,'score':score,'clinical':False,'recommendation':'Consider talking to someone you trust' if score<=7 else 'Continue checking in with yourself'}
@router.get('/wellness/results')
def results(u=Depends(current),s=Depends(db)):return [{'id':r.id,'answers':r.answers,'score':r.score,'created_at':r.created_at} for r in s.scalars(select(Assessment).where(Assessment.user_id==u.id).order_by(Assessment.id.desc()).limit(100))]
class UserChange(BaseModel): disabled:bool|None=None;role:str|None=None
@router.patch('/admin/users/{id}')
def change(id:int,p:UserChange,u=Depends(require('manage_users')),s=Depends(db)):
    if id==u.id:raise HTTPException(409,'Cannot modify own account')
    r=get(s,'user',id);lock(s,id);s.refresh(r,with_for_update=True)
    if 'admin' in roles_for(s,id) or p.role=='admin':raise HTTPException(403,'Admin changes require offline provisioning')
    if p.role is not None and p.role not in ROLES:raise HTTPException(422,'Unknown role')
    changes=p.model_dump(exclude_none=True);update(r,**changes)
    if p.role is not None: assign(s,id,[p.role])
    if p.disabled:
        for x in rows(s,'refresh',id):s.delete(x)
    s.add(Audit(actor=u.id,target=id,action=str(changes),created_at=now().isoformat()));s.commit();return {'id':id,'role':r.data['role'],'disabled':r.data.get('disabled',False)}
@router.get('/admin/audit')
def audit(u=Depends(require('manage_users')),s=Depends(db)):return [{'actor':r.actor,'target':r.target,'action':r.action,'created_at':r.created_at} for r in s.scalars(select(Audit).order_by(Audit.id.desc()).limit(100))]
@router.get('/users/me/permissions')
def permissions(u=Depends(current),s=Depends(db)):return sorted(permissions_for(s,u.id))
@router.get('/wallet')
def balance(u=Depends(current),s=Depends(db)):
    w=s.get(Wallet,u.id);return {'balance':w.balance if w else 0,'currency':'INR','unit':'paise','transactions':[{'id':r.id,'amount':r.amount,'reference':r.reference} for r in s.scalars(select(Ledger).where(Ledger.user_id==u.id).order_by(Ledger.id.desc()).limit(100))],'payments_enabled':False}
class Order(BaseModel):amount:int=Field(ge=100,le=1000000)
@router.post('/payments/orders')
def order(p:Order,u=Depends(current),s=Depends(db)):
    if os.getenv('ENABLE_TEST_PAYMENTS')!='1':raise HTTPException(503,'Test payments disabled')
    r=Payment(user_id=u.id,amount=p.amount,status='PENDING');s.add(r);s.commit();return {'id':r.id,'amount':r.amount,'status':r.status,'test':True}
@router.post('/admin/payments/{id}/test-confirm')
def confirm(id:int,u=Depends(require('test_payments')),s=Depends(db)):
    if os.getenv('ENABLE_TEST_PAYMENTS')!='1':raise HTTPException(503,'Test payments disabled')
    r=s.get(Payment,id)
    if not r:raise HTTPException(404,'Order not found')
    lock(s,r.user_id);s.refresh(r,with_for_update=True)
    if r.status=='PENDING':move(s,r.user_id,r.amount,f'test-payment:{id}');r.status='PAID';s.commit()
    return {'status':r.status,'test':True}
@router.get('/subscriptions/plans')
def plans(s=Depends(db)):
    return [{'id':p.code,'price':p.price,'daily_chats':p.daily_chats,'duration_days':p.duration_days,'currency':'INR','unit':'paise'} for p in list_plans(s)]
@router.get('/subscriptions/me')
def subscription(u=Depends(current),s=Depends(db)):
    p=plan(s,u.id);usage=s.get(Usage,(u.id,now().date().isoformat()));return {'plan':p,'used':usage.count if usage else 0,'limit':get_plan(s,p).daily_chats}
@router.post('/subscriptions/plus')
def purchase(u=Depends(current),s=Depends(db)):
    lock(s,u.id)
    if plan(s,u.id)=='plus':raise HTTPException(409,'Already subscribed')
    config=get_plan(s,'plus')
    move(s,u.id,-config.price,f'subscription:{uuid.uuid4()}');s.merge(Subscription(user_id=u.id,plan='plus',expires=(now()+timedelta(days=config.duration_days)).isoformat()));s.commit();return {'plan':'plus'}
@router.post('/presence/heartbeat')
def heartbeat(device: str = 'default', u=Depends(current)):
    from app.services.presence import heartbeat as beat
    if not 1 <= len(device) <= 100:
        raise HTTPException(422, 'Invalid device identifier')
    return beat(u.id, device)

@router.get('/presence/me')
def presence(u=Depends(current)):
    from app.services.presence import status
    return status(u.id)
