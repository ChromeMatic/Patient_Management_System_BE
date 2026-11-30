import os
import jwt
import resend
import secrets
from pwdlib import PasswordHash
from dotenv import load_dotenv
from datetime import datetime, timedelta, timezone
from typing import Optional
from fastapi import HTTPException, status
from sqlalchemy.orm import Session
from modals.db_modals import Users
from user_authenication.auth_class import EditUser, RestPasswordInsert
from users.users_services import get_user_by_usernme


load_dotenv()

test_email_api = os.environ.get("EMAIL_API")
if not test_email_api:
    raise RuntimeError("EMAIL_API environment variable is required")

algorithm = os.getenv("ALGORITHM")
email_api = os.getenv("EMAIL_API")
email_from = os.getenv("FROM_EMAIL")
email_template = os.getenv("RESET_TEMPLATE")
secret_key = os.getenv("SECRET_KEY")
minutes = float(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES"))
hash_slat = os.getenv("SALT")
password_hash = PasswordHash.recommended()

# Generate email reset code
def generate_reset_code(lenght:int =7) -> str:
    if lenght < 5:
        raise ValueError("length must be at least 5")
    upper_bound = 10**lenght
    return f"{secrets.randbelow(upper_bound):0{lenght}}"


# This function is responsible for password hashing
def get_password_hashed(plain_password:str):
    return password_hash.hash(password=plain_password)

# This function verify user password
def verify_user_password(plain_password:str,hashed_password) -> bool:
    return password_hash.verify(password=plain_password,hash=hashed_password)

# This user by user function get
def get_user_info(db:Session,username:str):
    try:
        user = db.query(Users).filter(
            Users.username == username
        ).first()

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Unauthorized User."
            )
        else:
            return user
    except Exception:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Please check user cred."
        )
    
# Verify JWT Access Token
def verify_jwt_access_token(jwt_token:str,db:Session):
    try:

        payload = jwt.decode(jwt_token,key=secret_key,algorithms=[algorithm])
        role:str = payload.get("sub")

        if role is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="User's creditials could not be verified.",
                headers={"WWW-Authenticate":"Bearer"}
            )
        
        return  role
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Error in verifing JWT token: {err}"
        )


    
# Create JWT Access Token
def create_access_token(user:str,role:str, expires_delta:Optional[timedelta]):
   try:
        
        to_encode = { 'id':str(user),'sub':role }
        expires_at = datetime.now(timezone.utc) + expires_delta
        to_encode.update({'exp':expires_at})

        jwt_token = jwt.encode(payload=to_encode,key=secret_key,algorithm=algorithm)
        return jwt_token
   
   except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Error in JWT-Token creation: {err}"
        )
   
# Authenticate User
def   authenticate_user(db:Session, username:str, password:str):
    try:
        user = get_user_info(db=db,username=username)

        if not user:
            raise HTTPException( 
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found."
            )
        if not verify_user_password(plain_password=password,hashed_password=user.password):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incorrect password."
            )
       
        jwt_token = create_access_token(user=user.id,role=user.role,expires_delta=timedelta(minutes=(int(minutes))))

        return {
            "frist_name": user.frist_name,
            "last_name": user.last_name,
            "access_token": jwt_token,
            "token_type": 'bearer'
        }
    
    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Please check user cred: {err}"
        )


async def send_reset_Password_code(db:Session,value:RestPasswordInsert):
    resend.api_key = email_api
    try:

        user = get_user_by_usernme(db=db,usernaame=value.emailAdress)

        if user is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found"
            )
        else:

            params: resend.Emails.SendParams = {
                    "from":f"{email_from}",
                    "to":f"{value.emailAdress}",
                    "subject":"Password Reset Request",
                    "template":{
                        "id":email_template,
                        "variables":{
                            "RESET_CODE":generate_reset_code(7),
                            "username": value.emailAdress,
                            "year":datetime.now().strftime("%Y"),
                            "exp_time":"8 minutes"
                    }
                }
            }

            result = await resend.Emails.send_async(params=params)
            email_Id = result.get("id") if isinstance(result, dict) else getattr(result, "id", None)

            if not email_Id:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Reset email fails to send."
                )
            return "Rset code sent to your email."

    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
             detail=f"Error: {err}"
        )


def userPasswordReset(db:Session, user_edit:EditUser):
    try:

        userdata = get_user_info(db=db,username=user_edit.username)

        if userdata is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="User not found."
            )
        else:
            userdata.password = get_password_hashed(user_edit.password)
            return "Password edited.."

    except Exception as err:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=f"Please check user cred: {err}"
        )