from pydantic import BaseModel, EmailStr

class RegisterEmailRequest(BaseModel):
    email: EmailStr