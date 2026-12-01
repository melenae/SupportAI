from pydantic import BaseModel,Field,ConfigDict
from typing import Literal,Any

class LoginIn(BaseModel):
    email: str=Field(min_length=5,max_length=320,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    password: str=Field(min_length=1,max_length=256)
class UserOut(BaseModel):
    id:str;email:str;name:str;role:str;is_active:bool
    model_config=ConfigDict(from_attributes=True)
class UserCreate(BaseModel):
    email:str=Field(min_length=5,max_length=320,pattern=r'^[^\s@]+@[^\s@]+\.[^\s@]+$')
    name:str=Field(min_length=2,max_length=160)
    password:str=Field(min_length=14,max_length=256)
    role:Literal['admin','operator']='operator'
class TicketCreate(BaseModel):
    customer_id:str;subject:str=Field(min_length=2,max_length=500);message:str=Field(min_length=1,max_length=12000)
class TicketPatch(BaseModel):
    status:str|None=None;priority:Literal['P1','P2','P3','P4']|None=None;assignee:str|None=None
class MessageIn(BaseModel):
    body:str=Field(min_length=1,max_length=12000);sender:Literal['operator','customer']='operator'
class NoteIn(BaseModel): body:str=Field(min_length=1,max_length=5000)
class AgentIn(BaseModel): ticket_id:str;message:str|None=None
class AgentResult(BaseModel):
    intent:str
    category:Literal['Order Status','Shipping and Delivery','Returns and Refunds','Payments','Account Access','Product Information','Subscription','Technical Issue','Other']
    priority:Literal['P1','P2','P3','P4']
    confidence:float=Field(ge=0,le=1)
    response:str
    escalation_required:bool
    escalation_reason:str|None
    internal_summary:str
class SearchIn(BaseModel): query:str=Field(min_length=2,max_length=2000);top_k:int|None=Field(default=None,ge=1,le=20);category:str|None=None
class RefundIn(BaseModel): order_id:str;amount:float=Field(gt=0);reason:str=Field(min_length=3,max_length=2000)
class ConfigPatch(BaseModel):
    model:str|None=None;temperature:float|None=Field(default=None,ge=0,le=2);confidence_threshold:float|None=Field(default=None,ge=0,le=1);top_k:int|None=Field(default=None,ge=1,le=20);auto_response:bool|None=None;enabled_tools:list[str]|None=None
class UserPatch(BaseModel):
    name:str|None=Field(default=None,min_length=2,max_length=160);role:Literal['admin','operator']|None=None;is_active:bool|None=None;password:str|None=Field(default=None,min_length=14,max_length=256)
