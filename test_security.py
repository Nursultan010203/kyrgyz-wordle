from backend.security import (
    hash_password,
    verify_password,
    create_access_token,
    decode_access_token
)

password = "kyrgyz123"

hashed = hash_password(password)

print("Hashed password:", hashed)
print("Correct password:", verify_password(password, hashed))
print("Wrong password:", verify_password("wrong123", hashed))

token = create_access_token({"sub": "nursultan"})

print("JWT:", token)
print("Decoded token:", decode_access_token(token))