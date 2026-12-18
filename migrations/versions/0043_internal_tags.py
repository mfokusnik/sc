"""Staff-only tags for clients and orders. Labels are informational, not rules."""
from alembic import op
import sqlalchemy as sa

revision='0043'
down_revision='0042'
branch_labels=None
depends_on=None

# Frozen initial templates: nothing is assigned to real clients or orders.
DEFAULTS=[
    ('client','Постоянный клиент','Учитывать историю обслуживания.','star',True),
    ('client','Корпоративный клиент','Уточнить реквизиты и контактное лицо.','building',True),
    ('client','Индивидуальные условия','Уточнить ранее согласованные условия; скидка не применяется автоматически.','handshake',True),
    ('client','Связь по сообщению','Предпочтительный способ связи — уточнить у клиента.','message',True),
    ('client','Уточнить оплату','Проверить прошлую договорённость или расчёт; не является подтверждением долга.','wallet',False),
    ('client','Ранее был спор','Уточнить контекст предыдущего обращения и договорённости.','alert',False),
    ('client','Согласовать с руководителем','При необходимости обсудить условия обслуживания с руководителем.','user',False),
    ('order','Срочность согласована','Проверить обещанный срок и возможность выполнения.','clock',True),
    ('order','Сохранить данные','Уточнить условия работы с данными перед вмешательством.','shield',True),
    ('order','Фото до разборки','Зафиксировать исходное состояние техники.','camera',True),
    ('order','Запчасть клиента','Уточнить происхождение и согласованные условия установки.','package',True),
    ('order','Уточнить комплектацию','Сверить переданные принадлежности и их состояние.','check',True),
    ('order','Согласовать дополнительные работы','Проверить договорённости перед изменением объёма работ.','message',True),
    ('order','Особые условия выдачи','Уточнить, кому и на каких условиях передать технику.','user',False),
]

def upgrade():
    tags=op.create_table('internal_tags',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('scope',sa.String(12),nullable=False),
        sa.Column('name',sa.String(80),nullable=False),
        sa.Column('name_key',sa.String(160),nullable=False),
        sa.Column('description',sa.String(300),nullable=False),
        sa.Column('icon',sa.String(24),nullable=False),
        sa.Column('show_in_summary',sa.Boolean(),nullable=False),
        sa.Column('active',sa.Boolean(),nullable=False),
        sa.CheckConstraint("scope IN ('client','order')",name='ck_internal_tag_scope'),
        sa.UniqueConstraint('scope','name_key',name='uq_internal_tag_scope_name'))
    op.create_table('internal_tag_assignments',
        sa.Column('id',sa.Integer(),primary_key=True),
        sa.Column('tag_id',sa.Integer(),sa.ForeignKey('internal_tags.id'),nullable=False),
        sa.Column('client_id',sa.Integer(),sa.ForeignKey('clients.id',ondelete='CASCADE'),nullable=True),
        sa.Column('order_id',sa.Integer(),sa.ForeignKey('orders.id',ondelete='CASCADE'),nullable=True),
        sa.Column('note',sa.String(500),nullable=False),
        sa.Column('actor_id',sa.Integer(),sa.ForeignKey('users.id',ondelete='SET NULL'),nullable=True),
        sa.Column('created_at',sa.DateTime(),nullable=False),
        sa.CheckConstraint('(client_id IS NOT NULL AND order_id IS NULL) OR (client_id IS NULL AND order_id IS NOT NULL)',name='ck_internal_tag_target'),
        sa.UniqueConstraint('client_id','tag_id',name='uq_internal_tag_client'),
        sa.UniqueConstraint('order_id','tag_id',name='uq_internal_tag_order'))
    for col in ('tag_id','client_id','order_id'):
        op.create_index('ix_internal_tag_assignments_'+col,'internal_tag_assignments',[col])
    op.bulk_insert(tags,[dict(scope=scope,name=name,name_key=name.casefold(),description=description,
                               icon=icon,show_in_summary=visible,active=True)
                         for scope,name,description,icon,visible in DEFAULTS])

def downgrade():
    op.drop_table('internal_tag_assignments')
    op.drop_table('internal_tags')
