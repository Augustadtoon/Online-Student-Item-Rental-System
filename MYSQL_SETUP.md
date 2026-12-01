# MySQL/phpMyAdmin setup

The app can use the existing SQLite database or MySQL/MariaDB. This guide uses XAMPP's MySQL service.

## Create the database

1. Start **Apache** and **MySQL** in XAMPP.
2. Open `http://localhost/phpmyadmin`.
3. Create a database named `school_items` using `utf8mb4_unicode_ci`.

## Configure the app

Copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml`. For a default XAMPP installation, the file can contain:

```toml
[database]
engine = "mysql"
host = "127.0.0.1"
port = 3306
user = "root"
password = ""
database = "school_items"
```

Install dependencies and create the tables:

```powershell
.\venv\bin\python.exe -m pip install -r requirements.txt
.\venv\bin\python.exe init_db.py
```

The app creates the MySQL tables automatically when it starts. phpMyAdmin is used to view and manage those tables; the Streamlit app connects to MySQL directly.

## Copy existing SQLite data

After creating the MySQL tables, run:

```powershell
.\venv\bin\python.exe migrate_sqlite_to_mysql.py
```

This copies the records from `database/school_items.db` into MySQL. Make a backup before migrating. Do not commit `.streamlit/secrets.toml` because it contains database credentials.

## Start the app

```powershell
.\venv\bin\python.exe -m streamlit run app.py
```

To switch back to SQLite, remove `.streamlit/secrets.toml` or set `engine = "sqlite"`.
