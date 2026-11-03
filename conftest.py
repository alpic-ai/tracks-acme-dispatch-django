def pytest_configure():
    from django.conf import settings

    # Real password stretching adds nothing to these tests but wall-clock time.
    settings.PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]
