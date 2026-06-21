# PyMySQL вместо mysqlclient — проще ставится на Windows и на VPS.
try:
    import pymysql
    pymysql.install_as_MySQLdb()
except ImportError:
    pass
