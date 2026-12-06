from pydantic import BaseModel, Field, ConfigDict, field_validator
from typing import Literal
from datetime import date
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

class Strict(BaseModel):
    model_config=ConfigDict(extra='forbid',str_strip_whitespace=True)
class Login(Strict):
    login:str=Field(min_length=1,max_length=80)
    password:str=Field(min_length=1,max_length=256)
class UserIn(Login):
    email:str=Field(default='',max_length=254)
    name:str=Field(min_length=1,max_length=160)
    password:str=Field(min_length=12,max_length=256)
    roles:list[Literal['director','reception','engineer','buyer','admin','finance']]=Field(min_length=1,max_length=6)
class UserUpdate(Strict):
    login:str|None=Field(default=None,min_length=1,max_length=80)
    email:str|None=Field(default=None,max_length=254)
    name:str=Field(min_length=1,max_length=160)
    roles:list[Literal['director','reception','engineer','buyer','admin','finance']]=Field(min_length=1,max_length=6)
    active:bool
    password:str|None=Field(default=None,min_length=12,max_length=256)
class Intake(Strict):
    client_id:int|None=None
    return_order_id:int|None=Field(default=None,ge=1)
    return_line_id:int|None=Field(default=None,ge=1)
    name:str=Field(default='',max_length=200)
    phone:str=Field(default='',max_length=50)
    category:str=Field(pattern=r'^[a-z][a-z0-9-]{0,35}
    equipment_type:str=Field(default='',max_length=36)
    device:str=Field(min_length=1,max_length=240)
    issue:str=Field(min_length=1,max_length=4000)
    kit:str=Field(default='',max_length=2000)
    condition:str=Field(default='',max_length=2000)
    attributes:dict[str,str]=Field(default_factory=dict,max_length=40)
    diagnosis_fee:int|None=Field(default=None,ge=0,le=100000000)
    diagnosis_conditional:bool|None=None
    storage_key:str=Field(default='',max_length=36)
    extra_fields:dict[str,str]=Field(default_factory=dict,max_length=40)
    @field_validator('extra_fields')
    @classmethod
    def extra_size(cls,v):
        if any(len(k)>36 or len(x)>1000 for k,x in v.items()):raise ValueError('Поле приёмки слишком длинное')
        return v
    @field_validator('attributes')
    @classmethod
    def attr_size(cls,v):
        if any(len(k)>100 or len(x)>1000 for k,x in v.items()): raise ValueError('Характеристика слишком длинная')
        if any(k.startswith('legacy_') or k in ('intake_kind','cartridge_batch','custom_search','custom_values','_status_variant','_equipment_type') for k in v): raise ValueError('Служебные характеристики недоступны для записи')
        if len(v.get('serial_number',''))>160: raise ValueError('Серийный номер слишком длинный')
        if 'serial_number' in v: v={**v,'serial_number':v['serial_number'].strip()}
        return v
class Version(Strict): version:int=Field(ge=1)
class OrderPatch(Version):
    status:str|None=None
    status_variant:str|None=Field(default=None,max_length=36)
    equipment_type:str|None=Field(default=None,max_length=36)
    diagnosis:str|None=Field(default=None,max_length=8000)
    internal_note:str|None=Field(default=None,max_length=8000)
    assignee_id:int|None=None
    serial_number:str|None=Field(default=None,max_length=160)
    device:str|None=Field(default=None,min_length=1,max_length=240)
    issue:str|None=Field(default=None,min_length=1,max_length=4000)
    kit:str|None=Field(default=None,max_length=2000)
    condition:str|None=Field(default=None,max_length=2000)
    extra_fields:dict[str,str]|None=Field(default=None,max_length=40)
    @field_validator('extra_fields')
    @classmethod
    def extra_bounds(cls,v):
        if v is not None and any(len(k)>36 or len(x)>1000 for k,x in v.items()):raise ValueError('Слишком длинное дополнительное поле')
        return v
class PaymentIn(Version):
    paid:bool
    issue:bool=False
class WarrantyDecision(Version):
    decision:Literal['pending','covered','not_covered']
    note:str=Field(default='',max_length=2000)
class WarrantyIn(Version):
    months:int|None=Field(ge=1,le=1200)
LineKind=Literal['labor','part','outsource','unclassified']
class PriceIn(Strict):
    wage_mode:Literal['inherit','percent','fixed','none']='inherit'
    wage_value:int=Field(default=0,ge=0,le=100000000)
    line_kind:LineKind='unclassified'
    category:Literal['pc','laptop','phone','tablet','printer','cartridge','tv','navigation','monitor','console','audio','network','ups','other']
    model:str=Field(default='',max_length=160)
    aliases:list[str]=Field(default_factory=list,max_length=30)
    title:str=Field(min_length=1,max_length=200)
    price:int=Field(ge=0,le=100000000)
    cost:int=Field(default=0,ge=0,le=100000000)
    active:bool=True
    @field_validator('aliases')
    @classmethod
    def alias_size(cls,v):
        if any(len(s)>160 for s in v): raise ValueError('Слишком длинный псевдоним')
        return v
class LineIn(Version):
    line_kind:LineKind='unclassified'
    price_item_id:int|None=None
    title:str=Field(default='',max_length=200)
    qty:int=Field(default=1,ge=1,le=100)
    unit_price:int|None=Field(default=None,ge=0,le=100000000)
    unit_cost:int=Field(default=0,ge=0,le=100000000)
    warranty_months:int|None=Field(default=None,ge=1,le=1200)
class LinePatch(Version):
    line_kind:LineKind|None=None
    title:str=Field(min_length=1,max_length=200)
    qty:int=Field(ge=1,le=100)
    unit_price:int=Field(ge=0,le=100000000)
    discount:int=Field(default=0,ge=0,le=10000000000)

class RuleIn(Strict):
    name:str=Field(min_length=1,max_length=200)
    category:str=Field(default='',pattern=r'^([a-z][a-z0-9-]{0,35})?
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
)
    equipment_type:str=Field(default='',max_length=36)
    device:str=Field(min_length=1,max_length=240)
    issue:str=Field(min_length=1,max_length=4000)
    kit:str=Field(default='',max_length=2000)
    condition:str=Field(default='',max_length=2000)
    attributes:dict[str,str]=Field(default_factory=dict,max_length=40)
    diagnosis_fee:int|None=Field(default=None,ge=0,le=100000000)
    diagnosis_conditional:bool|None=None
    storage_key:str=Field(default='',max_length=36)
    extra_fields:dict[str,str]=Field(default_factory=dict,max_length=40)
    @field_validator('extra_fields')
    @classmethod
    def extra_size(cls,v):
        if any(len(k)>36 or len(x)>1000 for k,x in v.items()):raise ValueError('Поле приёмки слишком длинное')
        return v
    @field_validator('attributes')
    @classmethod
    def attr_size(cls,v):
        if any(len(k)>100 or len(x)>1000 for k,x in v.items()): raise ValueError('Характеристика слишком длинная')
        if any(k.startswith('legacy_') or k in ('intake_kind','cartridge_batch','custom_search','custom_values','_status_variant','_equipment_type') for k in v): raise ValueError('Служебные характеристики недоступны для записи')
        if len(v.get('serial_number',''))>160: raise ValueError('Серийный номер слишком длинный')
        if 'serial_number' in v: v={**v,'serial_number':v['serial_number'].strip()}
        return v
class Version(Strict): version:int=Field(ge=1)
class OrderPatch(Version):
    status:str|None=None
    status_variant:str|None=Field(default=None,max_length=36)
    equipment_type:str|None=Field(default=None,max_length=36)
    diagnosis:str|None=Field(default=None,max_length=8000)
    internal_note:str|None=Field(default=None,max_length=8000)
    assignee_id:int|None=None
    serial_number:str|None=Field(default=None,max_length=160)
    device:str|None=Field(default=None,min_length=1,max_length=240)
    issue:str|None=Field(default=None,min_length=1,max_length=4000)
    kit:str|None=Field(default=None,max_length=2000)
    condition:str|None=Field(default=None,max_length=2000)
    extra_fields:dict[str,str]|None=Field(default=None,max_length=40)
    @field_validator('extra_fields')
    @classmethod
    def extra_bounds(cls,v):
        if v is not None and any(len(k)>36 or len(x)>1000 for k,x in v.items()):raise ValueError('Слишком длинное дополнительное поле')
        return v
class PaymentIn(Version):
    paid:bool
    issue:bool=False
class WarrantyDecision(Version):
    decision:Literal['pending','covered','not_covered']
    note:str=Field(default='',max_length=2000)
class WarrantyIn(Version):
    months:int|None=Field(ge=1,le=1200)
LineKind=Literal['labor','part','outsource','unclassified']
class PriceIn(Strict):
    wage_mode:Literal['inherit','percent','fixed','none']='inherit'
    wage_value:int=Field(default=0,ge=0,le=100000000)
    line_kind:LineKind='unclassified'
    category:str=Field(pattern=r'^[a-z][a-z0-9-]{0,35}
    model:str=Field(default='',max_length=160)
    aliases:list[str]=Field(default_factory=list,max_length=30)
    title:str=Field(min_length=1,max_length=200)
    price:int=Field(ge=0,le=100000000)
    cost:int=Field(default=0,ge=0,le=100000000)
    active:bool=True
    @field_validator('aliases')
    @classmethod
    def alias_size(cls,v):
        if any(len(s)>160 for s in v): raise ValueError('Слишком длинный псевдоним')
        return v
class LineIn(Version):
    line_kind:LineKind='unclassified'
    price_item_id:int|None=None
    title:str=Field(default='',max_length=200)
    qty:int=Field(default=1,ge=1,le=100)
    unit_price:int|None=Field(default=None,ge=0,le=100000000)
    unit_cost:int=Field(default=0,ge=0,le=100000000)
    warranty_months:int|None=Field(default=None,ge=1,le=1200)
class LinePatch(Version):
    line_kind:LineKind|None=None
    title:str=Field(min_length=1,max_length=200)
    qty:int=Field(ge=1,le=100)
    unit_price:int=Field(ge=0,le=100000000)
    discount:int=Field(default=0,ge=0,le=10000000000)

class RuleIn(Strict):
    name:str=Field(min_length=1,max_length=200)
    category:Literal['','pc','laptop','phone','tablet','printer','cartridge','tv','navigation','monitor','console','audio','network','ups','other']=''
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
)
    model:str=Field(default='',max_length=160)
    aliases:list[str]=Field(default_factory=list,max_length=30)
    title:str=Field(min_length=1,max_length=200)
    price:int=Field(ge=0,le=100000000)
    cost:int=Field(default=0,ge=0,le=100000000)
    active:bool=True
    @field_validator('aliases')
    @classmethod
    def alias_size(cls,v):
        if any(len(s)>160 for s in v): raise ValueError('Слишком длинный псевдоним')
        return v
class LineIn(Version):
    line_kind:LineKind='unclassified'
    price_item_id:int|None=None
    title:str=Field(default='',max_length=200)
    qty:int=Field(default=1,ge=1,le=100)
    unit_price:int|None=Field(default=None,ge=0,le=100000000)
    unit_cost:int=Field(default=0,ge=0,le=100000000)
    warranty_months:int|None=Field(default=None,ge=1,le=1200)
class LinePatch(Version):
    line_kind:LineKind|None=None
    title:str=Field(min_length=1,max_length=200)
    qty:int=Field(ge=1,le=100)
    unit_price:int=Field(ge=0,le=100000000)
    discount:int=Field(default=0,ge=0,le=10000000000)

class RuleIn(Strict):
    name:str=Field(min_length=1,max_length=200)
    category:Literal['','pc','laptop','phone','tablet','printer','cartridge','tv','navigation','monitor','console','audio','network','ups','other']=''
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
)
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
)
    equipment_type:str=Field(default='',max_length=36)
    device:str=Field(min_length=1,max_length=240)
    issue:str=Field(min_length=1,max_length=4000)
    kit:str=Field(default='',max_length=2000)
    condition:str=Field(default='',max_length=2000)
    attributes:dict[str,str]=Field(default_factory=dict,max_length=40)
    diagnosis_fee:int|None=Field(default=None,ge=0,le=100000000)
    diagnosis_conditional:bool|None=None
    storage_key:str=Field(default='',max_length=36)
    extra_fields:dict[str,str]=Field(default_factory=dict,max_length=40)
    @field_validator('extra_fields')
    @classmethod
    def extra_size(cls,v):
        if any(len(k)>36 or len(x)>1000 for k,x in v.items()):raise ValueError('Поле приёмки слишком длинное')
        return v
    @field_validator('attributes')
    @classmethod
    def attr_size(cls,v):
        if any(len(k)>100 or len(x)>1000 for k,x in v.items()): raise ValueError('Характеристика слишком длинная')
        if any(k.startswith('legacy_') or k in ('intake_kind','cartridge_batch','custom_search','custom_values','_status_variant','_equipment_type') for k in v): raise ValueError('Служебные характеристики недоступны для записи')
        if len(v.get('serial_number',''))>160: raise ValueError('Серийный номер слишком длинный')
        if 'serial_number' in v: v={**v,'serial_number':v['serial_number'].strip()}
        return v
class Version(Strict): version:int=Field(ge=1)
class OrderPatch(Version):
    status:str|None=None
    status_variant:str|None=Field(default=None,max_length=36)
    equipment_type:str|None=Field(default=None,max_length=36)
    diagnosis:str|None=Field(default=None,max_length=8000)
    internal_note:str|None=Field(default=None,max_length=8000)
    assignee_id:int|None=None
    serial_number:str|None=Field(default=None,max_length=160)
    device:str|None=Field(default=None,min_length=1,max_length=240)
    issue:str|None=Field(default=None,min_length=1,max_length=4000)
    kit:str|None=Field(default=None,max_length=2000)
    condition:str|None=Field(default=None,max_length=2000)
    extra_fields:dict[str,str]|None=Field(default=None,max_length=40)
    @field_validator('extra_fields')
    @classmethod
    def extra_bounds(cls,v):
        if v is not None and any(len(k)>36 or len(x)>1000 for k,x in v.items()):raise ValueError('Слишком длинное дополнительное поле')
        return v
class PaymentIn(Version):
    paid:bool
    issue:bool=False
class WarrantyDecision(Version):
    decision:Literal['pending','covered','not_covered']
    note:str=Field(default='',max_length=2000)
class WarrantyIn(Version):
    months:int|None=Field(ge=1,le=1200)
LineKind=Literal['labor','part','outsource','unclassified']
class PriceIn(Strict):
    wage_mode:Literal['inherit','percent','fixed','none']='inherit'
    wage_value:int=Field(default=0,ge=0,le=100000000)
    line_kind:LineKind='unclassified'
    category:str=Field(pattern=r'^[a-z][a-z0-9-]{0,35}
    model:str=Field(default='',max_length=160)
    aliases:list[str]=Field(default_factory=list,max_length=30)
    title:str=Field(min_length=1,max_length=200)
    price:int=Field(ge=0,le=100000000)
    cost:int=Field(default=0,ge=0,le=100000000)
    active:bool=True
    @field_validator('aliases')
    @classmethod
    def alias_size(cls,v):
        if any(len(s)>160 for s in v): raise ValueError('Слишком длинный псевдоним')
        return v
class LineIn(Version):
    line_kind:LineKind='unclassified'
    price_item_id:int|None=None
    title:str=Field(default='',max_length=200)
    qty:int=Field(default=1,ge=1,le=100)
    unit_price:int|None=Field(default=None,ge=0,le=100000000)
    unit_cost:int=Field(default=0,ge=0,le=100000000)
    warranty_months:int|None=Field(default=None,ge=1,le=1200)
class LinePatch(Version):
    line_kind:LineKind|None=None
    title:str=Field(min_length=1,max_length=200)
    qty:int=Field(ge=1,le=100)
    unit_price:int=Field(ge=0,le=100000000)
    discount:int=Field(default=0,ge=0,le=10000000000)

class RuleIn(Strict):
    name:str=Field(min_length=1,max_length=200)
    category:str=Field(default='',pattern=r'^([a-z][a-z0-9-]{0,35})?
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
)
    model:str=Field(default='',max_length=160)
    aliases:list[str]=Field(default_factory=list,max_length=30)
    title:str=Field(min_length=1,max_length=200)
    price:int=Field(ge=0,le=100000000)
    cost:int=Field(default=0,ge=0,le=100000000)
    active:bool=True
    @field_validator('aliases')
    @classmethod
    def alias_size(cls,v):
        if any(len(s)>160 for s in v): raise ValueError('Слишком длинный псевдоним')
        return v
class LineIn(Version):
    line_kind:LineKind='unclassified'
    price_item_id:int|None=None
    title:str=Field(default='',max_length=200)
    qty:int=Field(default=1,ge=1,le=100)
    unit_price:int|None=Field(default=None,ge=0,le=100000000)
    unit_cost:int=Field(default=0,ge=0,le=100000000)
    warranty_months:int|None=Field(default=None,ge=1,le=1200)
class LinePatch(Version):
    line_kind:LineKind|None=None
    title:str=Field(min_length=1,max_length=200)
    qty:int=Field(ge=1,le=100)
    unit_price:int=Field(ge=0,le=100000000)
    discount:int=Field(default=0,ge=0,le=10000000000)

class RuleIn(Strict):
    name:str=Field(min_length=1,max_length=200)
    category:Literal['','pc','laptop','phone','tablet','printer','cartridge','tv','navigation','monitor','console','audio','network','ups','other']=''
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
)
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
)
    model:str=Field(default='',max_length=160)
    aliases:list[str]=Field(default_factory=list,max_length=30)
    title:str=Field(min_length=1,max_length=200)
    price:int=Field(ge=0,le=100000000)
    cost:int=Field(default=0,ge=0,le=100000000)
    active:bool=True
    @field_validator('aliases')
    @classmethod
    def alias_size(cls,v):
        if any(len(s)>160 for s in v): raise ValueError('Слишком длинный псевдоним')
        return v
class LineIn(Version):
    line_kind:LineKind='unclassified'
    price_item_id:int|None=None
    title:str=Field(default='',max_length=200)
    qty:int=Field(default=1,ge=1,le=100)
    unit_price:int|None=Field(default=None,ge=0,le=100000000)
    unit_cost:int=Field(default=0,ge=0,le=100000000)
    warranty_months:int|None=Field(default=None,ge=1,le=1200)
class LinePatch(Version):
    line_kind:LineKind|None=None
    title:str=Field(min_length=1,max_length=200)
    qty:int=Field(ge=1,le=100)
    unit_price:int=Field(ge=0,le=100000000)
    discount:int=Field(default=0,ge=0,le=10000000000)

class RuleIn(Strict):
    name:str=Field(min_length=1,max_length=200)
    category:str=Field(default='',pattern=r'^([a-z][a-z0-9-]{0,35})?
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
)
    message:str=Field(min_length=1,max_length=2000)
    starts:date|None=None
    ends:date|None=None
    min_total:int=Field(default=0,ge=0,le=100000000)
    priority:int=Field(default=0,ge=-10000,le=10000)
    active:bool=True
    item_id:int|None=None
    discount:int=Field(default=0,ge=0,le=100000000)
class RulePatch(RuleIn): revision:int=Field(ge=1)
class PartIn(Version):
    status:Literal['recommended','requested']='requested'
    title:str=Field(min_length=1,max_length=240)
    qty:int=Field(default=1,ge=1,le=1000)
    note:str=Field(default='',max_length=4000)
    estimated:int=Field(default=0,ge=0,le=100000000)
class PartPatch(Version):
    status:str|None=None
    purchased_title:str|None=Field(default=None,min_length=1,max_length=240)
    estimated:int|None=Field(default=None,ge=0,le=100000000)
    payment:Literal['unpaid','paid']|None=None
    actual:int|None=Field(default=None,ge=0,le=100000000)
    supplier:str|None=Field(default=None,max_length=200)
class OrgIn(Strict):
    brand_name:str=Field(default='',max_length=200)
    accent: str=Field(default='teal',pattern=r'^(?:teal|blue|indigo|violet|gray|orange|#[0-9a-fA-F]{6})$')
    name:str=Field(min_length=1,max_length=200)
    inn:str=Field(default='',max_length=20)
    ogrn:str=Field(default='',max_length=20)
    address:str=Field(default='',max_length=300)
    phone:str=Field(default='',max_length=50)
    terms:str=Field(default='',max_length=4000)
    diagnosis_fee:int=Field(default=0,ge=0,le=100000000)
    timezone:str=Field(default='Asia/Novosibirsk',max_length=80)
    @field_validator('timezone')
    @classmethod
    def tz(cls,v):
        try: ZoneInfo(v)
        except (ZoneInfoNotFoundError,ValueError): raise ValueError('Неизвестный часовой пояс IANA')
        return v
class DocIn(Version): kind:Literal['intake','estimate','completion']
