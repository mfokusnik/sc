"""Shared rules for optional assignment and claiming open work."""
from fastapi import HTTPException
from .models import User

def validate_assignee(db,uid):
    if uid is None:return None
    user=db.get(User,uid)
    if not user or not user.active or 'engineer' not in user.roles:
        raise HTTPException(422,'Назначьте активного инженера')
    return user

def validate_claim(order,user):
    if not user.active or 'engineer' not in user.roles:
        raise HTTPException(403,'Взять заявку на себя может инженер')
    if order.archived or order.status in ('ready','issued','cancelled'):
        raise HTTPException(422,'Эта заявка не доступна для взятия в работу')
    if order.assignee_id is not None:
        raise HTTPException(409,'У заявки уже есть исполнитель. Обновите карточку')
