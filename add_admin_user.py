from app import add_user, load_users

load_users()
success, msg = add_user('admin', 'Admin@1234', 'admin')
print(success, msg)
