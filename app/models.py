from datetime import date, datetime, timezone
from sqlalchemy import String, Text, Integer, BigInteger, Boolean, Date, DateTime, ForeignKey, JSON, UniqueConstraint, CheckConstraint, LargeBinary
from sqlalchemy.orm import Mapped, mapped_column
from .db import Base

def now(): return datetime.now(timezone.utc).replace(tzinfo=None)

class User(Base):
    __tablename__='users'
    id: Mapped[int] = mapped_column(primary_key=True)
    login: Mapped[str] = mapped_column(String(80), unique=True)
    name: Mapped[str] = mapped_column(String(160))
    password_hash: Mapped[str] = mapped_column(Text)
    roles: Mapped[list] = mapped_column(JSON)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    email: Mapped[str] = mapped_column(String(254), default='')
    commission_percent: Mapped[int|None] = mapped_column(Integer, nullable=True)

class StaffProfile(Base):
    __tablename__='staff_profiles'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    position: Mapped[str] = mapped_column(String(160),default='')
    duties: Mapped[list|None] = mapped_column(JSON,nullable=True)
    duty_note: Mapped[str] = mapped_column(Text,default='')
    avatar: Mapped[bytes|None] = mapped_column(LargeBinary,nullable=True,deferred=True)
    avatar_version: Mapped[str|None] = mapped_column(String(64),nullable=True)

class UserWorkspace(Base):
    __tablename__='user_workspaces'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    preferences: Mapped[dict] = mapped_column(JSON,default=dict)
    activity: Mapped[dict] = mapped_column(JSON,default=dict)
    journal: Mapped[dict] = mapped_column(JSON,default=dict)

class PersonalBookmark(Base):
    __tablename__='personal_bookmarks'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id',ondelete='CASCADE'),primary_key=True)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)

class PersonalNote(Base):
    __tablename__='personal_notes'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id',ondelete='CASCADE'),index=True)
    title: Mapped[str] = mapped_column(String(200),default='')
    body: Mapped[str] = mapped_column(Text,default='')
    refs: Mapped[list] = mapped_column(JSON,default=list)
    pinned: Mapped[bool] = mapped_column(Boolean,default=False)
    done: Mapped[bool] = mapped_column(Boolean,default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    updated_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    version: Mapped[int] = mapped_column(Integer,default=1,nullable=False)
    __mapper_args__={'version_id_col':version}

class LoginSession(Base):
    __tablename__='login_sessions'
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id',ondelete='CASCADE'), index=True)
    csrf: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime, index=True)

class Client(Base):
    __tablename__='clients'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    phone: Mapped[str] = mapped_column(String(50))
    phone_key: Mapped[str] = mapped_column(String(32), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

class Order(Base):
    __tablename__='orders'
    id: Mapped[int] = mapped_column(primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey('clients.id'), index=True)
    category: Mapped[str] = mapped_column(String(40), index=True)
    device: Mapped[str] = mapped_column(String(240))
    issue: Mapped[str] = mapped_column(Text)
    kit: Mapped[str] = mapped_column(Text, default='')
    condition: Mapped[str] = mapped_column(Text, default='')
    attributes: Mapped[dict] = mapped_column(JSON, default=dict)
    status: Mapped[str] = mapped_column(String(30), default='received', index=True)
    series: Mapped[str|None] = mapped_column(String(24), nullable=True)
    sequence: Mapped[int|None] = mapped_column(Integer, nullable=True)
    archived: Mapped[bool] = mapped_column(Boolean,default=False,index=True)
    storage_key: Mapped[str] = mapped_column(String(36),default='',index=True)
    intake_details: Mapped[list] = mapped_column(JSON,default=list)
    diagnosis_price_id: Mapped[int|None] = mapped_column(ForeignKey('price_items.id'),nullable=True)
    diagnosis_title: Mapped[str] = mapped_column(String(200),default='')
    callback_on: Mapped[date|None] = mapped_column(Date,nullable=True,index=True)
    wage_trigger: Mapped[str|None] = mapped_column(String(20),nullable=True)
    ready_since: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    diagnosis_fee: Mapped[int] = mapped_column(BigInteger, default=0)
    diagnosis_conditional: Mapped[bool] = mapped_column(Boolean, default=True)
    paid_at: Mapped[datetime|None] = mapped_column(DateTime, nullable=True)
    paid_by: Mapped[int|None] = mapped_column(ForeignKey('users.id'), nullable=True)
    paid_total: Mapped[int|None] = mapped_column(BigInteger, nullable=True)
    issued_on: Mapped[date|None] = mapped_column(Date, nullable=True)
    outsource_vendor: Mapped[str] = mapped_column(String(240), default='')
    outsource_note: Mapped[str] = mapped_column(Text, default='')
    outsource_cost: Mapped[int|None] = mapped_column(BigInteger, nullable=True)
    outsource_paid_at: Mapped[datetime|None] = mapped_column(DateTime, nullable=True)
    return_order_id: Mapped[int|None] = mapped_column(ForeignKey('orders.id'), nullable=True, index=True)
    return_evidence: Mapped[dict|None] = mapped_column(JSON, nullable=True)
    warranty_decision: Mapped[str|None] = mapped_column(String(20), nullable=True)
    diagnosis: Mapped[str] = mapped_column(Text, default='')
    internal_note: Mapped[str] = mapped_column(Text, default='')
    assignee_id: Mapped[int|None] = mapped_column(ForeignKey('users.id'), nullable=True)
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now, index=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    __mapper_args__={'version_id_col':version}
    __table_args__=(UniqueConstraint('series','sequence',name='uq_order_series_sequence'),)

class OrderPayment(Base):
    __tablename__='order_payments'
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'),index=True)
    actor_id: Mapped[int|None] = mapped_column(ForeignKey('users.id'),nullable=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    kind: Mapped[str] = mapped_column(String(20))
    method: Mapped[str] = mapped_column(String(20),default='unspecified')
    note: Mapped[str] = mapped_column(String(1000),default='')
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now,index=True)
    __table_args__=(CheckConstraint('amount != 0'),)

class PriceItem(Base):
    __tablename__='price_items'
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(40))
    model: Mapped[str] = mapped_column(String(160), default='')
    line_kind: Mapped[str] = mapped_column(String(20), default='unclassified')
    wage_mode: Mapped[str] = mapped_column(String(16),default='inherit')
    wage_value: Mapped[int] = mapped_column(BigInteger,default=0)
    aliases: Mapped[list] = mapped_column(JSON, default=list)
    title: Mapped[str] = mapped_column(String(200))
    price: Mapped[int] = mapped_column(BigInteger)
    cost: Mapped[int] = mapped_column(BigInteger, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    __table_args__=(CheckConstraint('price >= 0'),CheckConstraint('cost >= 0'),)

class CommercialRule(Base):
    __tablename__='commercial_rules'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    category: Mapped[str] = mapped_column(String(40), default='')
    message: Mapped[str] = mapped_column(Text)
    starts: Mapped[str] = mapped_column(String(10), default='')
    ends: Mapped[str] = mapped_column(String(10), default='')
    min_total: Mapped[int] = mapped_column(BigInteger, default=0)
    priority: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    revision: Mapped[int] = mapped_column(Integer, default=1)
    item_id: Mapped[int|None] = mapped_column(ForeignKey('price_items.id'), nullable=True)
    discount: Mapped[int] = mapped_column(BigInteger, default=0)
    __mapper_args__={'version_id_col':revision}

class OrderLine(Base):
    __tablename__='order_lines'
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'), index=True)
    price_item_id: Mapped[int|None] = mapped_column(ForeignKey('price_items.id'), nullable=True)
    title: Mapped[str] = mapped_column(String(200))
    qty: Mapped[int] = mapped_column(Integer, default=1)
    unit_price: Mapped[int] = mapped_column(BigInteger)
    unit_cost: Mapped[int] = mapped_column(BigInteger, default=0)
    discount: Mapped[int] = mapped_column(BigInteger, default=0)
    warranty_months: Mapped[int|None] = mapped_column(Integer, nullable=True)
    is_diagnosis: Mapped[bool] = mapped_column(Boolean,default=False)
    performed_by_id: Mapped[int|None] = mapped_column(ForeignKey('users.id',name='fk_order_lines_performed_by'),nullable=True)
    line_kind: Mapped[str] = mapped_column(String(20), default='unclassified')
    rule_id: Mapped[int|None] = mapped_column(ForeignKey('commercial_rules.id'), nullable=True)
    rule_revision: Mapped[int|None] = mapped_column(Integer, nullable=True)
    __table_args__=(CheckConstraint('qty > 0'),CheckConstraint('unit_price >= 0'),CheckConstraint('discount >= 0 AND discount <= qty * unit_price'),UniqueConstraint('order_id','rule_id'),)

class PartRequest(Base):
    __tablename__='part_requests'
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'), index=True)
    title: Mapped[str] = mapped_column(String(240))
    qty: Mapped[int] = mapped_column(Integer, default=1)
    note: Mapped[str] = mapped_column(Text, default='')
    status: Mapped[str] = mapped_column(String(30), default='requested', index=True)
    payment: Mapped[str] = mapped_column(String(20), default='unpaid')
    paid_at: Mapped[datetime|None] = mapped_column(DateTime, nullable=True)
    estimated: Mapped[int] = mapped_column(BigInteger, default=0)
    actual: Mapped[int|None] = mapped_column(BigInteger, nullable=True)
    supplier: Mapped[str] = mapped_column(String(200), default='')
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    version: Mapped[int] = mapped_column(Integer, default=1)
    __mapper_args__={'version_id_col':version}

class Organization(Base):
    __tablename__='organization'
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200), default='Сервисный центр')
    accent: Mapped[str] = mapped_column(String(16), default='teal', server_default='teal')
    brand_icon: Mapped[bytes|None] = mapped_column(LargeBinary, nullable=True)
    brand_name: Mapped[str] = mapped_column(String(200), default='', server_default='')
    inn: Mapped[str] = mapped_column(String(20), default='')
    ogrn: Mapped[str] = mapped_column(String(20), default='')
    address: Mapped[str] = mapped_column(String(300), default='')
    phone: Mapped[str] = mapped_column(String(50), default='')
    terms: Mapped[str] = mapped_column(Text, default='Стоимость ремонта согласовывается отдельно до начала работ.')
    diagnosis_fee: Mapped[int] = mapped_column(BigInteger, default=0)
    timezone: Mapped[str] = mapped_column(String(80), default='Asia/Novosibirsk')
    order_series: Mapped[str] = mapped_column(String(24),default='')
    next_sequence: Mapped[int] = mapped_column(Integer,default=1)
    unclaimed_days: Mapped[int] = mapped_column(Integer,default=180)
    callback_days: Mapped[int] = mapped_column(Integer,default=1)
    status_labels: Mapped[dict] = mapped_column(JSON,default=dict)
    intake_policy: Mapped[dict] = mapped_column(JSON,default=dict)
    journal_layout: Mapped[list] = mapped_column(JSON,default=list)
    storage_locations: Mapped[list] = mapped_column(JSON,default=list)
    review_rules: Mapped[list] = mapped_column(JSON,default=list)
    wage_trigger: Mapped[str] = mapped_column(String(20),default='paid_issued',server_default='paid_issued')
    wage_default_percent: Mapped[int|None] = mapped_column(Integer,nullable=True)
    wage_refill_fixed: Mapped[int|None] = mapped_column(BigInteger,nullable=True)
    wage_rules: Mapped[dict] = mapped_column(JSON,default=dict)
    wage_bonus_rules: Mapped[list|None] = mapped_column(JSON,nullable=True)
    device_library_enabled: Mapped[bool] = mapped_column(Boolean,default=False,server_default='false')

class DeviceModel(Base):
    __tablename__='device_models'
    id: Mapped[int] = mapped_column(primary_key=True)
    category: Mapped[str] = mapped_column(String(40),index=True)
    identity: Mapped[str] = mapped_column(String(240))
    name: Mapped[str] = mapped_column(String(240))
    aliases: Mapped[list] = mapped_column(JSON,default=list)
    exact_keys: Mapped[str] = mapped_column(Text)
    search_text: Mapped[str] = mapped_column(Text)
    specs: Mapped[dict] = mapped_column(JSON,default=dict)
    consumables: Mapped[list] = mapped_column(JSON,default=list)
    source: Mapped[str] = mapped_column(String(200))
    source_url: Mapped[str] = mapped_column(String(1000),default='')
    active: Mapped[bool] = mapped_column(Boolean,default=True)
    __table_args__=(UniqueConstraint('category','identity'),)

class Document(Base):
    __tablename__='documents'
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'), index=True)
    kind: Mapped[str] = mapped_column(String(30))
    revision: Mapped[int] = mapped_column(Integer)
    snapshot: Mapped[dict] = mapped_column(JSON)
    digest: Mapped[str] = mapped_column(String(64))
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__=(UniqueConstraint('order_id','kind','revision'),)

class Attachment(Base):
    __tablename__='attachments'
    id: Mapped[int] = mapped_column(primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'), index=True)
    document_id: Mapped[int|None] = mapped_column(ForeignKey('documents.id'), nullable=True, index=True)
    kind: Mapped[str] = mapped_column(String(30))
    digest: Mapped[str] = mapped_column(String(64))
    mime: Mapped[str] = mapped_column(String(60))
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

class AuditEvent(Base):
    __tablename__='audit_events'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int|None] = mapped_column(ForeignKey('users.id'), nullable=True)
    kind: Mapped[str] = mapped_column(String(60), index=True)
    entity: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[int] = mapped_column(Integer)
    detail: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)

class CatalogProduct(Base):
    __tablename__='catalog_products'
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(240))
    category: Mapped[str] = mapped_column(String(100), default='')
    sku: Mapped[str] = mapped_column(String(100), default='')
    condition: Mapped[str] = mapped_column(String(16))
    description: Mapped[str] = mapped_column(Text, default='')
    location: Mapped[str] = mapped_column(String(100), default='')
    price: Mapped[int] = mapped_column(BigInteger)
    quantity: Mapped[int] = mapped_column(Integer, default=0)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    search_key: Mapped[str] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    __mapper_args__={'version_id_col':version}
    __table_args__=(CheckConstraint('price >= 0'),CheckConstraint('quantity >= 0'),CheckConstraint("condition IN ('new','used')"))

class LegacyImport(Base):
    __tablename__='legacy_imports'
    id: Mapped[int] = mapped_column(primary_key=True)
    source: Mapped[str] = mapped_column(String(100))
    kind: Mapped[str] = mapped_column(String(20))
    external_id: Mapped[str] = mapped_column(String(200))
    fingerprint: Mapped[str] = mapped_column(String(64))
    entity_id: Mapped[int] = mapped_column(Integer)
    imported_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now)
    __table_args__=(UniqueConstraint('source','kind','external_id'),)

class SetupState(Base):
    """Singleton row, also used as a database lock for first-run setup."""
    __tablename__='setup_state'
    id: Mapped[int] = mapped_column(primary_key=True)
    token_hash: Mapped[str|None] = mapped_column(String(64), nullable=True)
    expires_at: Mapped[datetime|None] = mapped_column(DateTime, nullable=True)

class PartAlternative(Base):
    __tablename__='part_alternatives'
    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int] = mapped_column(ForeignKey('part_requests.id'),index=True)
    proposed_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    original: Mapped[dict] = mapped_column(JSON)
    title: Mapped[str] = mapped_column(String(240))
    estimated: Mapped[int] = mapped_column(BigInteger)
    supplier: Mapped[str] = mapped_column(String(200),default='')
    note: Mapped[str] = mapped_column(Text,default='')
    state: Mapped[str] = mapped_column(String(20),default='pending')
    decision_note: Mapped[str] = mapped_column(Text,default='')
    decided_by: Mapped[int|None] = mapped_column(ForeignKey('users.id'),nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    decided_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)

class OrderComment(Base):
    __tablename__='order_comments'
    id: Mapped[int] = mapped_column(primary_key=True)
    part_id: Mapped[int|None] = mapped_column(ForeignKey('part_requests.id'),nullable=True,index=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'),index=True)
    author_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    reply_to_id: Mapped[int|None] = mapped_column(ForeignKey('order_comments.id'),nullable=True)
    body: Mapped[str] = mapped_column(Text,default='')
    refs: Mapped[list] = mapped_column(JSON,default=list)
    photo_ids: Mapped[list] = mapped_column(JSON,default=list)
    request_key: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    edited_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    deleted_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    pinned: Mapped[bool] = mapped_column(Boolean,default=False)
    version: Mapped[int] = mapped_column(Integer,default=1,nullable=False)
    __mapper_args__={'version_id_col':version}
    __table_args__=(UniqueConstraint('order_id','author_id','request_key',name='uq_comment_request'),)

class DiscussionSubscription(Base):
    __tablename__='discussion_subscriptions'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'),primary_key=True)
    scope: Mapped[str] = mapped_column(String(60),primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean,default=True)

class CommentReaction(Base):
    __tablename__='comment_reactions'
    comment_id: Mapped[int] = mapped_column(ForeignKey('order_comments.id'),primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'),primary_key=True)
    reaction: Mapped[str] = mapped_column(String(12),primary_key=True)

class StaffNotification(Base):
    __tablename__='staff_notifications'
    id: Mapped[int] = mapped_column(primary_key=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey('users.id'),index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    order_id: Mapped[int|None] = mapped_column(ForeignKey('orders.id'),nullable=True)
    wage_request_id: Mapped[int|None] = mapped_column(ForeignKey('wage_requests.id'),nullable=True)
    part_id: Mapped[int|None] = mapped_column(ForeignKey('part_requests.id'),nullable=True)
    comment_id: Mapped[int|None] = mapped_column(ForeignKey('order_comments.id'),nullable=True)
    kind: Mapped[str] = mapped_column(String(40))
    message: Mapped[str] = mapped_column(String(500))
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    read_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)

class RetailSale(Base):
    __tablename__='retail_sales'
    id: Mapped[int] = mapped_column(primary_key=True)
    product_id: Mapped[int] = mapped_column(ForeignKey('catalog_products.id'),index=True)
    client_id: Mapped[int] = mapped_column(ForeignKey('clients.id'),index=True)
    created_by: Mapped[int] = mapped_column(ForeignKey('users.id'))
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    sold_on: Mapped[date] = mapped_column(Date)
    serial: Mapped[str] = mapped_column(String(160),default='',index=True)
    quantity: Mapped[int] = mapped_column(Integer)
    unit_price: Mapped[int] = mapped_column(BigInteger)
    warranty_months: Mapped[int|None] = mapped_column(Integer,nullable=True)
    snapshot: Mapped[dict] = mapped_column(JSON)
    request_key: Mapped[str] = mapped_column(String(36),unique=True)

class WageEntry(Base):
    __tablename__='wage_entries'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'),index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    order_id: Mapped[int|None] = mapped_column(ForeignKey('orders.id'),nullable=True,index=True)
    kind: Mapped[str] = mapped_column(String(20))
    amount: Mapped[int] = mapped_column(BigInteger)
    basis: Mapped[int|None] = mapped_column(BigInteger,nullable=True)
    percent: Mapped[int|None] = mapped_column(Integer,nullable=True)
    note: Mapped[str] = mapped_column(Text,default='')
    breakdown: Mapped[list|None] = mapped_column(JSON,nullable=True)
    trigger: Mapped[str|None] = mapped_column(String(20),nullable=True)
    reverses_id: Mapped[int|None] = mapped_column(ForeignKey('wage_entries.id'),nullable=True,unique=True)
    request_key: Mapped[str|None] = mapped_column(String(36),nullable=True,unique=True)
    wage_request_id: Mapped[int|None] = mapped_column(ForeignKey('wage_requests.id',name='fk_wage_entries_request',use_alter=True),nullable=True,index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now,index=True)

class WageRequest(Base):
    __tablename__='wage_requests'
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id'),index=True)
    amount: Mapped[int] = mapped_column(BigInteger)
    note: Mapped[str] = mapped_column(Text,default='')
    state: Mapped[str] = mapped_column(String(20),default='pending')
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    decided_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    decided_by: Mapped[int|None] = mapped_column(ForeignKey('users.id'),nullable=True)
    entry_id: Mapped[int|None] = mapped_column(ForeignKey('wage_entries.id'),nullable=True)
    approved_amount: Mapped[int|None] = mapped_column(BigInteger,nullable=True)
    approved_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    approved_by: Mapped[int|None] = mapped_column(ForeignKey('users.id'),nullable=True)
    decision_note: Mapped[str] = mapped_column(Text,default='',server_default='')
    paid_amount: Mapped[int] = mapped_column(BigInteger,default=0,server_default='0')
    closed_note: Mapped[str] = mapped_column(Text,default='',server_default='')

class MailSettings(Base):
    __tablename__='mail_settings'
    id: Mapped[int] = mapped_column(primary_key=True)
    host: Mapped[str] = mapped_column(String(254),default='')
    port: Mapped[int] = mapped_column(Integer,default=587)
    sender: Mapped[str] = mapped_column(String(254),default='')
    username: Mapped[str] = mapped_column(String(254),default='')

class PasswordRecovery(Base):
    __tablename__='password_recovery'
    user_id: Mapped[int] = mapped_column(ForeignKey('users.id',ondelete='CASCADE'),primary_key=True)
    token_hash: Mapped[str] = mapped_column(String(64))
    created_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime)

# Consumables are independent of retail goods and order-specific part requests.
class TonerMaterial(Base):
    __tablename__='toner_materials'
    id: Mapped[int] = mapped_column(primary_key=True)
    unit: Mapped[str] = mapped_column(String(8),default='g',server_default='g')
    title: Mapped[str] = mapped_column(String(200),unique=True)
    grams: Mapped[int] = mapped_column(BigInteger,default=0)
    stock_cost: Mapped[int] = mapped_column(BigInteger,default=0)
    minimum: Mapped[int] = mapped_column(BigInteger,default=0)
    __table_args__=(CheckConstraint('grams >= 0'),CheckConstraint('stock_cost >= 0'),CheckConstraint('minimum >= 0'),)

class TonerNorm(Base):
    __tablename__='toner_norms'
    price_item_id: Mapped[int] = mapped_column(ForeignKey('price_items.id'),primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey('toner_materials.id'))
    grams: Mapped[int] = mapped_column(BigInteger)
    __table_args__=(CheckConstraint('grams > 0'),)

class TonerMovement(Base):
    __tablename__='toner_movements'
    id: Mapped[int] = mapped_column(primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey('toner_materials.id'),index=True)
    order_id: Mapped[int|None] = mapped_column(ForeignKey('orders.id'),nullable=True,index=True)
    actor_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    kind: Mapped[str] = mapped_column(String(20))
    grams: Mapped[int] = mapped_column(BigInteger)
    cost: Mapped[int] = mapped_column(BigInteger)
    supplier: Mapped[str] = mapped_column(String(200),default='')
    note: Mapped[str] = mapped_column(Text,default='')
    request_key: Mapped[str|None] = mapped_column(String(36),nullable=True,unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now,index=True)

class RefillCost(Base):
    __tablename__='refill_costs'
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id'),primary_key=True)
    cost: Mapped[int] = mapped_column(BigInteger,default=0)
    complete: Mapped[bool] = mapped_column(Boolean)
    details: Mapped[list] = mapped_column(JSON,default=list)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now,index=True)

class SharedJournal(Base):
    __tablename__='shared_journals'
    token: Mapped[str] = mapped_column(String(64),primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey('users.id'))
    filters: Mapped[dict] = mapped_column(JSON)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    expires_at: Mapped[datetime] = mapped_column(DateTime,index=True)

class DirectMessage(Base):
    __tablename__='direct_messages'
    id: Mapped[int] = mapped_column(primary_key=True)
    sender_id: Mapped[int] = mapped_column(ForeignKey('users.id'),index=True)
    recipient_id: Mapped[int] = mapped_column(ForeignKey('users.id'),index=True)
    body: Mapped[str] = mapped_column(Text,default='')
    refs: Mapped[list] = mapped_column(JSON,default=list)
    request_key: Mapped[str] = mapped_column(String(36))
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    read_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    reply_to_id: Mapped[int|None] = mapped_column(ForeignKey('direct_messages.id'),nullable=True)
    accepted_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    detected_refs: Mapped[list] = mapped_column(JSON,default=list)
    __table_args__=(UniqueConstraint('sender_id','request_key'),CheckConstraint('sender_id != recipient_id'),)

class DirectMessagePhoto(Base):
    __tablename__='direct_message_photos'
    id: Mapped[int] = mapped_column(primary_key=True)
    message_id: Mapped[int] = mapped_column(ForeignKey('direct_messages.id',ondelete='CASCADE'),index=True)
    digest: Mapped[str] = mapped_column(String(64))
    mime: Mapped[str] = mapped_column(String(60))
    data: Mapped[bytes] = mapped_column(LargeBinary)

class BackupSchedule(Base):
    __tablename__='backup_schedule'
    id: Mapped[int] = mapped_column(primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean,default=False)
    frequency: Mapped[str] = mapped_column(String(16),default='daily')
    hour: Mapped[int] = mapped_column(Integer,default=2)
    minute: Mapped[int] = mapped_column(Integer,default=0)
    weekday: Mapped[int] = mapped_column(Integer,default=0)
    month_days: Mapped[list] = mapped_column(JSON,default=lambda:[1])
    recipient: Mapped[str] = mapped_column(String(254),default='')
    password_token: Mapped[str] = mapped_column(Text,default='')
    retain: Mapped[int] = mapped_column(Integer,default=14)
    last_slot: Mapped[str] = mapped_column(String(16),default='')
    configured_at: Mapped[datetime] = mapped_column(DateTime,default=now)

class BackupRun(Base):
    __tablename__='backup_runs'
    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    finished_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    status: Mapped[str] = mapped_column(String(24),default='running')
    filename: Mapped[str] = mapped_column(String(100),default='')
    size: Mapped[int] = mapped_column(BigInteger,default=0)
    mail_status: Mapped[str] = mapped_column(String(24),default='not_requested')
    message: Mapped[str] = mapped_column(String(300),default='')

class RefillExtraNorm(Base):
    __tablename__='refill_extra_norms'
    price_item_id: Mapped[int] = mapped_column(ForeignKey('price_items.id'),primary_key=True)
    material_id: Mapped[int] = mapped_column(ForeignKey('toner_materials.id'),primary_key=True)
    grams: Mapped[int] = mapped_column(BigInteger)
    __table_args__=(CheckConstraint('grams > 0'),)


class CustomerTracking(Base):
    __tablename__='customer_tracking'
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id',ondelete='CASCADE'),primary_key=True)
    token: Mapped[str] = mapped_column(String(22),unique=True,nullable=False)
    window_started: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    attempts: Mapped[int] = mapped_column(Integer,default=0,nullable=False)


class PortalAccount(Base):
    __tablename__='portal_accounts'
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str|None] = mapped_column(String(254),unique=True,nullable=True)
    # A phone alias is populated only from a receipt+phone-verified order.
    # It is intentionally non-unique: shared numbers must fall back to email.
    phone: Mapped[str|None] = mapped_column(String(16),nullable=True,index=True)
    password_hash: Mapped[str|None] = mapped_column(Text,nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    failed_at: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    failures: Mapped[int] = mapped_column(Integer,default=0)
    mail_started: Mapped[datetime|None] = mapped_column(DateTime,nullable=True)
    mail_count: Mapped[int] = mapped_column(Integer,default=0)

class PortalSession(Base):
    __tablename__='portal_sessions'
    token_hash: Mapped[str] = mapped_column(String(64),primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey('portal_accounts.id',ondelete='CASCADE'),index=True)
    csrf: Mapped[str] = mapped_column(String(64))
    expires_at: Mapped[datetime] = mapped_column(DateTime,index=True)

class PortalGrant(Base):
    __tablename__='portal_grants'
    account_id: Mapped[int] = mapped_column(ForeignKey('portal_accounts.id',ondelete='CASCADE'),primary_key=True)
    order_id: Mapped[int] = mapped_column(ForeignKey('orders.id',ondelete='CASCADE'),primary_key=True)
    client_id: Mapped[int] = mapped_column(ForeignKey('clients.id',ondelete='CASCADE'))
    tracking_token: Mapped[str] = mapped_column(String(22))
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)

class PortalChallenge(Base):
    __tablename__='portal_challenges'
    email: Mapped[str] = mapped_column(String(254),primary_key=True)
    purpose: Mapped[str] = mapped_column(String(12),primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey('portal_accounts.id',ondelete='CASCADE'),index=True)
    token_hash: Mapped[str] = mapped_column(String(64))
    sent_at: Mapped[datetime] = mapped_column(DateTime)
    expires_at: Mapped[datetime] = mapped_column(DateTime,index=True)

class InternalTag(Base):
    """Reusable staff-only label; never a business rule."""
    __tablename__='internal_tags'
    id: Mapped[int] = mapped_column(primary_key=True)
    scope: Mapped[str] = mapped_column(String(12))
    name: Mapped[str] = mapped_column(String(80))
    name_key: Mapped[str] = mapped_column(String(160))
    description: Mapped[str] = mapped_column(String(300),default='')
    icon: Mapped[str] = mapped_column(String(24),default='tag')
    show_in_summary: Mapped[bool] = mapped_column(Boolean,default=False)
    active: Mapped[bool] = mapped_column(Boolean,default=True)
    __table_args__=(UniqueConstraint('scope','name_key',name='uq_internal_tag_scope_name'),
                    CheckConstraint("scope IN ('client','order')",name='ck_internal_tag_scope'))

class InternalTagAssignment(Base):
    __tablename__='internal_tag_assignments'
    id: Mapped[int] = mapped_column(primary_key=True)
    tag_id: Mapped[int] = mapped_column(ForeignKey('internal_tags.id'),index=True)
    client_id: Mapped[int|None] = mapped_column(ForeignKey('clients.id',ondelete='CASCADE'),index=True,nullable=True)
    order_id: Mapped[int|None] = mapped_column(ForeignKey('orders.id',ondelete='CASCADE'),index=True,nullable=True)
    note: Mapped[str] = mapped_column(String(500),default='')
    actor_id: Mapped[int|None] = mapped_column(ForeignKey('users.id',ondelete='SET NULL'),nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime,default=now)
    __table_args__=(CheckConstraint('(client_id IS NOT NULL AND order_id IS NULL) OR (client_id IS NULL AND order_id IS NOT NULL)',name='ck_internal_tag_target'),
                    UniqueConstraint('client_id','tag_id',name='uq_internal_tag_client'),
                    UniqueConstraint('order_id','tag_id',name='uq_internal_tag_order'))
