"""Portable expressions shared by local search and PostgreSQL indexes."""
from sqlalchemy import func, literal_column, Float
from .models import Order

def device_key():
    return func.lower(func.trim(Order.device))

def issue_key():
    return func.replace(func.lower(func.trim(Order.issue)),literal_column("'ё'"),literal_column("'е'"))

def model_key():
    return func.replace(device_key(),literal_column("'ё'"),literal_column("'е'"))

def postgres(db):
    return db.get_bind().dialect.name == 'postgresql'

def symptom_fts(query):
    config=literal_column("'russian'::regconfig")
    vector=func.to_tsvector(config,issue_key())
    return vector.bool_op('@@')(func.plainto_tsquery(config,query))

def similar_device(query):
    key=device_key()
    return key.bool_op('%')(query),func.similarity(key,query,type_=Float)
