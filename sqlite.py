import sqlite3

## Connet to sqlite
connection = sqlite3.connect("student.db")

##Create Cursor object to insert record , create record

cursor = connection.cursor()

## create the table 

table_info = """
create table STUDENT(NAME VARCHAR(25),CLASS VARCHAR(25),SECTION VARCHAR(25),MARKS INT)
"""

cursor.execute(table_info)


## Insert some more records 
cursor.execute('''insert into STUDENT values('krish','Data Science','A','90')''')
cursor.execute('''insert into STUDENT values('Gaurav','Data Science','A','99')''')
cursor.execute('''insert into STUDENT values('Om','Data Science','B','92')''')
cursor.execute('''insert into STUDENT values('Muthe','IT','C','65')''')

##Display all the records
print("The inserted records are :")
data = cursor.execute('''SELECT * FROM STUDENT''')


for row in data:
    print(row)
    
##Commit your Changes in database 
connection.commit()
connection.close() 


