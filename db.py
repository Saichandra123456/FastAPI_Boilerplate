"""Data Craetion"""

from datetime import datetime
import datetime
from pydantic import BaseModel

class StudentCreate(BaseModel):
    lname: str
    fname: str
    email: str
    password:str

class TokenSchema(BaseModel):
    access_token: str
    refresh_token: str

class ChangePasswordSchema(BaseModel):
    email: str
    old_password:str
    new_password: str


class LoginRequest(BaseModel):
    email: str
    password: str

class TokenCreate(BaseModel):
    user_id:str
    access_token:str
    refresh_token:str
    status:bool
    created_date:datetime.datetime
    
class refreshToken(BaseModel):
    refresh_token_value:str