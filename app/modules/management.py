from app.core.permissions import require
from fastapi import APIRouter,Depends,HTTPException
from pydantic import BaseModel,Field
from app.core.security import current,admin
from app.db.session import db
from app.db.repository import rows,get,out,update,add
from app.services.appointments import lock_record
router=APIRouter()
@router.get('/listeners/favorites')
def favorites(u=Depends(current),s=Depends(db)):
    result=[]
    for f in rows(s,'feedback',u.id):
        if f.data.get('favorite'):
            c=get(s,'chat',f.data['chat']); result.append({'listener_id':c.data['listener']})
    return list({r['listener_id']:r for r in result}.values())
@router.post('/bookings/{id}/cancel')
def cancel(id:int,u=Depends(current),s=Depends(db)):
    b=lock_record(s,'booking',id)
    if b.owner!=u.id:raise HTTPException(403,'Forbidden')
    if b.data['status'] == 'CANCELLED':
        return out(b)
    if b.data['status'] != 'BOOKED':
        raise HTTPException(409, 'Booking inactive')
    update(b,status='CANCELLED');b.key=None
    add(s,'notification',u.id,{'type':'BOOKING_CANCELLED','read':False})
    s.commit();return out(b)
class Review(BaseModel):status:str=Field(pattern='^(RESOLVED|DISMISSED)$')
@router.patch('/admin/reports/{id}')
def review(id:int,p:Review,u=Depends(require("moderate")),s=Depends(db)):
    r=get(s,'report',id);update(r,status=p.status,reviewed_by=u.id);s.commit();return out(r)
@router.get('/safety/resources')
def resources():return {'emergency_india':'112','tele_manas_india':'14416','notice':'Peer support is not emergency care or professional treatment.'}
