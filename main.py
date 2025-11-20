"""API Implementation"""

from datetime import datetime
from functools import wraps
from logging.config import dictConfig
import logging
import jwt
from fastapi import Depends, FastAPI,status,HTTPException
from sqlalchemy.orm import Session
from db import LoginRequest, StudentCreate,TokenSchema,ChangePasswordSchema,RefreshToken
from deps import JWTBearer
from utils import create_access_token,create_refresh_token, get_hashed_password, verify_password,JWT_SECRET_KEY,JWT_REFRESH_SECRET_KEY,ALGORITHM 
from config import engine,SessionLocal,Base,User,TokenTable
from loggers import LogConfig

dictConfig(LogConfig().get_dict())
logger = logging.getLogger("mycoolapp")
app = FastAPI()


Base.metadata.create_all(engine)
def get_db():
    """Session DB"""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()

#decorator required to access data
def token_required(func):
    """Token required decorator"""
    @wraps(func)
    def wrapper(**kwargs):
        payload = jwt.decode(kwargs['dependencies'], JWT_SECRET_KEY, ALGORITHM)
        user_id = payload['sub']
        data= kwargs['db'].query(TokenTable).filter_by(user_id=user_id,access_toke=kwargs['dependencies'],status=True).first()
        if data:
            return func(kwargs['dependencies'],kwargs['db'])
        else:
            return {'msg': "Token blocked"}    
    return wrapper


@app.get("/students/all")
def get_students(db: Session = Depends(get_db)):
    """get all user"""
    try:
        students = db.query(User).all()
        logger.info("details fetched successfully")
        return students
    except Exception as e:
        logger.error("An error occurred: %s", str(e))
        return {"error": "Internal server error"}



@app.post("/students/")
def signup(student: StudentCreate, db: Session = Depends(get_db)):
    """Signup API"""
    try:
        existing_user = db.query(User).filter(User.email == student.email).first()
        if existing_user:
            logger.warning("exist email Warning")
            return {"message": "Email already exists"}
            
        
        # encrypted_password = hashpw(student.password.encode('utf-8'), gensalt())
        hashed_password=get_hashed_password(student.password)
        new_user = User(lname=student.lname, fname=student.fname, email=student.email, password=hashed_password)
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        logger.info("User created successfully")
        return {"message": "User created successfully"}
    except Exception as e:
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail=str(e)) from e
 
 
@app.post('/login' ,response_model=TokenSchema)
def login(request: LoginRequest, db: Session = Depends(get_db)):
    """Login API"""
    user = db.query(User).filter(User.email == request.email).first()
    if user is None:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect email")
    hashed_pass = user.password
    if not verify_password(request.password, hashed_pass):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Incorrect password"
        )
    
    access=create_access_token(user.id)
    refresh = create_refresh_token(user.id)

    token_db = TokenTable(user_id=user.id,  access_toke=access,  refresh_toke=refresh, status=True)
    db.add(token_db)
    db.commit()
    db.refresh(token_db)
    return {
        "access_token": access,
        "refresh_token": refresh,
    }
    

@app.post("/changepassword")
def change_password(request: ChangePasswordSchema, dependencies=Depends((JWTBearer())), db: Session = Depends(get_db)):
    """Change Password API"""
    try:
        user = db.query(User).filter(User.email == request.email).first()
        if user is None:
            logger.error("Dummy Error")
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
        
        if not verify_password(request.old_password, user.password):
            # return {"message": "Invalid password"}
            logger.error("Dummy Error")
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Incorrect old password")
        encrypted_password = get_hashed_password(request.new_password)
        user.password = encrypted_password
        db.commit()
        logger.info("Dummy Info")
        return {"message": "Password changed successfully"}
    except HTTPException as http_exception:
        raise http_exception
    except Exception as e:
        logger.error("An error occurred: %s", str(e))
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="An error occurred while changing password") from e


@app.post('/logout')
@token_required
def logout(dependencies=Depends(JWTBearer()), db: Session = Depends(get_db)):
    """Logout API"""
    try:
        token=dependencies
        payload = jwt.decode(token, JWT_SECRET_KEY, ALGORITHM)
        user_id = payload['sub']
        token_record = db.query(TokenTable).all()
        info=[]
        for record in token_record :
            print("record",record)
            if (datetime.utcnow() - record.created_date).days >1:
                info.append(record.user_id)
        if info:
            existing_token = db.query( TokenTable).where(TokenTable.user_id.in_(info)).delete()
            db.commit()
            
        existing_token = db.query( TokenTable).filter( TokenTable.user_id == user_id,  TokenTable.access_toke==token).first()
        if existing_token:
            existing_token.status=False
            db.add(existing_token)
            db.commit()
            db.refresh(existing_token)
        return {"message":"Logout Successfully"} 
    except Exception as e:
        logger.error("An error occurred: %s", str(e))
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authenticated") from e
    
@app.post('/refresh-token')
def refresh_token(refresh_token: RefreshToken, db: Session = Depends(get_db)):
    try:
        payload = jwt.decode(refresh_token.refresh_token_value, JWT_REFRESH_SECRET_KEY, ALGORITHM)
        user_id = payload['sub']
        token_record = db.query(TokenTable).filter_by(refresh_toke=refresh_token.refresh_token_value).first()

        if not token_record:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Refresh token not found.")

        token_record.status=False
        db.commit()

        access_token = create_access_token(user_id)
        token_db = TokenTable(user_id=user_id,  access_toke=access_token,  refresh_toke=refresh_token.refresh_token_value, status=True)
        db.add(token_db)
        db.commit()
        db.refresh(token_db)

        logger.info("Access_token Received")
        return {"access_token": access_token}
    
    except Exception as e :
        logger.warning("Token refresh failed")
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Token refresh failed.")
