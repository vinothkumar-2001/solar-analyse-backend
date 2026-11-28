"""
solar_backend package init.
Install PyMySQL as the MySQL connector since mysqlclient may not be available.
"""
import pymysql
pymysql.install_as_MySQLdb()
