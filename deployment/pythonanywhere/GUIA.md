# Publicar el sistema en PythonAnywhere

Esta guía deja el sistema completo (sitio público, login, panel, reportes y publicaciones)
funcionando en `https://USUARIO.pythonanywhere.com`, igual que en local.

En todos los pasos, cambie **USUARIO** por su nombre de usuario de PythonAnywhere.

---

## 1. Crear la cuenta

1. Regístrese en https://www.pythonanywhere.com con el plan gratuito (**Beginner**).
2. El nombre de usuario forma la dirección del sitio. Por ejemplo, `aguasblancas`
   da `https://aguasblancas.pythonanywhere.com`.

## 2. Crear la base de datos MySQL

1. Pestaña **Databases**.
2. En *MySQL password*, defina una contraseña y guárdela. La necesitará en el `.env`.
3. En *Create a database*, escriba `matricula` y pulse **Create**.
   La base se llamará `USUARIO$matricula`.
4. Anote el **Database host address**: `USUARIO.mysql.pythonanywhere-services.com`.

## 3. Descargar el proyecto e instalar dependencias

Pestaña **Consoles** → **Bash**:

```bash
git clone https://github.com/Balrog343/SistemaGestion_InfoMatAB.git
cd SistemaGestion_InfoMatAB
mkvirtualenv --python=python3.13 infomat
pip install -r requirements.txt
```

> Use la versión de Python más reciente que ofrezca PythonAnywhere (`ls /usr/bin/python3*`
> la muestra). Si `pip install` falla con alguna versión de paquete, anote el error.

## 4. Crear el archivo `.env`

Primero genere una clave secreta:

```bash
python -c "import secrets; print(secrets.token_hex(32))"
```

Luego cree el archivo con `nano .env` y pegue lo siguiente (con sus datos):

```
FLASK_CONFIG=production
SECRET_KEY=la-clave-generada-arriba
DB_HOST=USUARIO.mysql.pythonanywhere-services.com
DB_PORT=3306
DB_USER=USUARIO
DB_PASSWORD=la-contraseña-mysql-del-paso-2
DB_NAME=USUARIO$matricula
INSTITUCION_NOMBRE=Centro Educativo Básico General Aguas Blancas
```

Para guardar en nano: `Ctrl+O`, `Enter`, `Ctrl+X`.
El `.env` **nunca** se sube a GitHub (está en `.gitignore`).

## 5. Crear las tablas y el primer usuario

Elija **una** de las dos opciones.

### Opción A: empezar con la base vacía

```bash
flask --app run db upgrade
flask --app run seed-datos
flask --app run create-user directora
```

El último comando pide nombre completo, rol (`administrador`) y contraseña
(mínimo 12 caracteres, con letras y números).

### Opción B: llevar los datos que ya tiene en local

1. En su computadora (PowerShell), exporte la base local:
   ```powershell
   mysqldump -u matricula_app -p --no-tablespaces --result-file=respaldo.sql matricula_aguas_blancas
   ```
   Use `--result-file` y no `> respaldo.sql`: en PowerShell, `>` guarda el archivo en UTF-16
   y MySQL no podría leerlo.
2. En PythonAnywhere, pestaña **Files**, suba `respaldo.sql` a `/home/USUARIO/`.
3. En la consola Bash:
   ```bash
   mysql -u USUARIO -h USUARIO.mysql.pythonanywhere-services.com -p 'USUARIO$matricula' < ~/respaldo.sql
   rm ~/respaldo.sql
   ```
   El respaldo ya incluye las tablas, los usuarios y la versión de las migraciones.
   **No** ejecute `db upgrade` ni `seed-datos` en este caso.
4. Imágenes de publicaciones: suba los archivos `.webp` de la carpeta local
   `instance/publicaciones/` a `/home/USUARIO/SistemaGestion_InfoMatAB/instance/publicaciones/`
   (créela con `mkdir -p instance/publicaciones` si no existe).

El respaldo contiene datos personales de menores: bórrelo del servidor después de importarlo
y no lo suba a GitHub.

## 6. Crear la aplicación web

Pestaña **Web** → **Add a new web app**:

1. **Next** → **Manual configuration** (no elija "Flask") → la misma versión de Python del paso 3.
2. En la página de la aplicación, configure:
   - **Virtualenv**: `/home/USUARIO/.virtualenvs/infomat`
   - **Source code**: `/home/USUARIO/SistemaGestion_InfoMatAB`
   - **Static files**: URL `/static/` → Directory `/home/USUARIO/SistemaGestion_InfoMatAB/app/static`
   - **Force HTTPS**: activado. Es obligatorio, porque la sesión solo funciona por HTTPS en producción.
3. Abra el enlace **WSGI configuration file**, borre todo su contenido y pegue el de
   [`wsgi.py`](wsgi.py) (cambiando USUARIO). Guarde.
4. Pulse el botón verde **Reload**.

Abra `https://USUARIO.pythonanywhere.com`. Debe ver la portada, y en *Acceso Administrativo*
el login.

Si algo falla, revise el **Error log** en la pestaña Web.

## 7. Actualizar el sitio después de cambios

Cuando suba cambios a GitHub, en la consola Bash de PythonAnywhere:

```bash
cd ~/SistemaGestion_InfoMatAB
workon infomat
git pull
pip install -r requirements.txt   # solo si cambiaron las dependencias
flask --app run db upgrade        # solo si hay migraciones nuevas
```

Después pulse **Reload** en la pestaña Web.

## 8. Mantenimiento del plan gratuito

- Cada 3 meses, entre a la pestaña **Web** y pulse **Run until 3 months from today**.
  Si no lo hace, el sitio se desactiva (los datos no se pierden).
- Restablecer una contraseña olvidada:
  `flask --app run reset-password directora` (desde la consola Bash, con `workon infomat`).
- Haga respaldos periódicos de la base desde la consola con `mysqldump`.

## 9. Enlazar desde GitHub Pages

En `docs/index.html`, cambie los dos enlaces `acceso.html` por
`https://USUARIO.pythonanywhere.com/auth/login`. Así, el botón *Acceso Administrativo* de la
página de GitHub lleva al login real.
