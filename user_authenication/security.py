from pwdlib import PasswordHash

password_hash = PasswordHash.recommended()


def get_password_hashed(plain_password: str) -> str:
    return password_hash.hash(password=plain_password)


def verify_user_password(plain_password: str, hashed_password: str) -> bool:
    return password_hash.verify(password=plain_password, hash=hashed_password)