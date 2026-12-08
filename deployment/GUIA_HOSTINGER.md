# Publicar el sistema en un VPS de Hostinger

Esta guía deja el sistema completo (sitio público, login, panel, reportes y publicaciones)
funcionando en `https://cebaguasblancas.tech`, igual que en local.

```
Internet ──HTTPS──► nginx ──► gunicorn (Flask) ──► MySQL
                     └─► /static/ (CSS, JS, imágenes)
```

**Antes de empezar necesita:**

- Un **VPS** de Hostinger (el plan KVM 1 es suficiente). El "Web Hosting" compartido no sirve:
  no ejecuta Flask.
- El dominio **`cebaguasblancas.tech`**. Es obligatorio, porque en producción la sesión solo
  funciona por HTTPS y el certificado gratuito necesita un dominio. La guía y
  `nginx/infomat.conf` ya lo usan.

En toda la guía, cambie `IP_DEL_VPS` por la dirección IP del VPS (hPanel → VPS → Resumen).

Los comandos que empiezan con `PS>` se escriben en **PowerShell, en su computadora**.
Los demás se escriben **en el servidor**, conectado por SSH.

**Archivos del repositorio que usa esta guía:**

| Archivo | Para qué |
|---|---|
| [`systemd/infomat.service`](systemd/infomat.service) | Mantiene la aplicación en marcha (gunicorn) |
| [`nginx/infomat.conf`](nginx/infomat.conf) | Recibe las visitas y sirve los archivos estáticos |
| [`respaldo.sh`](respaldo.sh) | Respaldo diario de la base de datos y las imágenes |
| [`actualizar.sh`](actualizar.sh) | Aplica en el servidor los cambios subidos a GitHub |

---

## 1. Crear el VPS

1. En hPanel → **VPS** → elija el plan y, como sistema operativo, **Ubuntu 24.04** sin panel
   (*Plain OS*).
2. Defina una contraseña de root segura y guárdela.
3. Anote la **IP** del VPS.

## 2. Apuntar el dominio al VPS

En el administrador DNS de su dominio (si es de Hostinger: hPanel → **Dominios** → **DNS / Nameservers**),
cree o edite dos registros:

| Tipo | Nombre | Apunta a |
|---|---|---|
| A | `@` | `IP_DEL_VPS` |
| A | `www` | `IP_DEL_VPS` |

Si el dominio estuvo configurado antes para GitHub Pages, **borre** los registros que apuntan a
GitHub: los `A` con IP `185.199.108.153` a `185.199.111.153`, los `AAAA` de GitHub y el `CNAME` de
`www` hacia `balrog343.github.io`. Si quedan, parte de las visitas llegaría a GitHub en lugar del VPS.
La página de GitHub Pages seguirá disponible en `https://balrog343.github.io/SistemaGestion_InfoMatAB/`.

El cambio puede tardar desde minutos hasta unas horas. Puede seguir con los pasos siguientes mientras tanto.
Para comprobarlo, `ping cebaguasblancas.tech` debe mostrar la IP del VPS.

## 3. Primera conexión y usuario de trabajo

```
PS> ssh root@IP_DEL_VPS
```

Ya en el servidor, actualice el sistema y cree el usuario `infomat`, que es con el que funcionará la aplicación:

```bash
apt update && apt upgrade -y
adduser infomat                 # pide una contraseña: guárdela
usermod -aG sudo infomat
```

Active el firewall (solo SSH y web):

```bash
ufw allow OpenSSH
ufw allow 'Nginx Full' 2>/dev/null || ufw allow 80,443/tcp
ufw enable
```

Cierre la sesión (`exit`) y vuelva a entrar con el nuevo usuario. Desde aquí, todo se hace como `infomat`:

```
PS> ssh infomat@IP_DEL_VPS
```

> Recomendado: configure una llave SSH (`ssh-keygen` y `ssh-copy-id` desde su computadora) y
> luego desactive el acceso de root por contraseña.

## 4. Instalar los programas

```bash
sudo apt install -y python3-venv python3-dev mysql-server nginx certbot python3-certbot-nginx git
```

Ubuntu 24.04 trae Python 3.12. Todas las dependencias del proyecto se instalan con esa versión.

## 5. Crear la base de datos

```bash
sudo mysql
```

Dentro de MySQL (cambie `CONTRASEÑA_BD` por una contraseña larga y guárdela):

```sql
CREATE DATABASE matricula_aguas_blancas CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;
CREATE USER 'matricula_app'@'localhost' IDENTIFIED BY 'CONTRASEÑA_BD';
GRANT ALL PRIVILEGES ON matricula_aguas_blancas.* TO 'matricula_app'@'localhost';
FLUSH PRIVILEGES;
EXIT;
```

MySQL solo acepta conexiones desde el propio servidor: no queda expuesto a Internet.

## 6. Descargar el proyecto y configurarlo

```bash
sudo mkdir -p /srv/infomat
sudo chown infomat:infomat /srv/infomat
git clone https://github.com/Balrog343/SistemaGestion_InfoMatAB.git /srv/infomat
cd /srv/infomat
python3 -m venv venv
venv/bin/pip install -r requirements.txt
```

Genere una clave secreta y cópiela:

```bash
venv/bin/python -c "import secrets; print(secrets.token_hex(32))"
```

Cree el archivo `.env` con `nano .env`:

```
FLASK_CONFIG=production
SECRET_KEY=la-clave-generada-arriba
DB_HOST=localhost
DB_PORT=3306
DB_USER=matricula_app
DB_PASSWORD=CONTRASEÑA_BD
DB_NAME=matricula_aguas_blancas
INSTITUCION_NOMBRE=Centro Educativo Básico General Aguas Blancas
```

Guarde con `Ctrl+O`, `Enter`, `Ctrl+X`, y proteja el archivo:

```bash
chmod 600 .env
```

### Crear las tablas: elija UNA opción

**Opción A: empezar con la base vacía**

```bash
export FLASK_CONFIG=production
venv/bin/flask --app run db upgrade
venv/bin/flask --app run seed-datos
venv/bin/flask --app run create-user directora
```

El último comando pide el nombre completo, el rol (`administrador`) y una contraseña
(mínimo 12 caracteres, con letras y números).

**Opción B: llevar los datos que ya tiene en local**

1. En su computadora, exporte la base local y súbala con las imágenes de las publicaciones:
   ```
   PS> cd C:\Users\esteb\Desktop\SistemaGestion_InfoMatAB
   PS> & "C:\Program Files\MySQL\MySQL Server 8.4\bin\mysqldump.exe" -u matricula_app -p --no-tablespaces --result-file=respaldo.sql matricula_aguas_blancas
   PS> scp respaldo.sql infomat@IP_DEL_VPS:/home/infomat/
   PS> scp -r instance/publicaciones infomat@IP_DEL_VPS:/srv/infomat/instance/
   PS> del respaldo.sql
   ```
   Use `--result-file` y no `> respaldo.sql`: en PowerShell, `>` guarda el archivo en UTF-16 y
   MySQL no podría leerlo. Si `scp -r` falla porque falta la carpeta, cree antes en el servidor
   `mkdir -p /srv/infomat/instance`.
2. En el servidor:
   ```bash
   mysql -u matricula_app -p matricula_aguas_blancas < ~/respaldo.sql
   rm ~/respaldo.sql
   ```
   El respaldo ya incluye las tablas, los usuarios y la versión de las migraciones:
   **no** ejecute `db upgrade` ni `seed-datos`.

El respaldo contiene datos personales de menores: bórrelo después de importarlo
(los comandos anteriores ya lo hacen) y nunca lo suba a GitHub.

## 7. Poner la aplicación en marcha (gunicorn + systemd)

```bash
sudo cp /srv/infomat/deployment/systemd/infomat.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now infomat
systemctl status infomat        # debe decir "active (running)"; salga con q
curl -I http://127.0.0.1:8000/  # debe responder "HTTP/1.1 200 OK"
```

Si no arranca, el motivo aparece en `journalctl -u infomat -n 50`.

## 8. Configurar nginx

```bash
sudo cp /srv/infomat/deployment/nginx/infomat.conf /etc/nginx/sites-available/infomat
sudo ln -s /etc/nginx/sites-available/infomat /etc/nginx/sites-enabled/
sudo rm -f /etc/nginx/sites-enabled/default
sudo nginx -t && sudo systemctl reload nginx
```

En este punto, `http://cebaguasblancas.tech` ya debe mostrar la portada. El **login todavía no funciona**:
necesita HTTPS (paso siguiente).

## 9. Activar HTTPS

Cuando el dominio ya apunte al VPS (paso 2):

```bash
sudo certbot --nginx -d cebaguasblancas.tech -d www.cebaguasblancas.tech
```

Acepte los términos y escriba un correo para los avisos de vencimiento. Certbot instala el
certificado, redirige HTTP a HTTPS y lo renueva solo (puede comprobarlo con
`sudo certbot renew --dry-run`).

Abra `https://cebaguasblancas.tech`, entre en **Acceso Administrativo** e inicie sesión: el sistema ya está en línea.

## 10. Respaldos automáticos

Guarde las credenciales de MySQL para el script de respaldo:

```bash
nano ~/.my.cnf
```

```
[client]
user=matricula_app
password=CONTRASEÑA_BD
```

```bash
chmod 600 ~/.my.cnf
mkdir -m 700 -p ~/respaldos
bash /srv/infomat/deployment/respaldo.sh     # prueba: debe decir "Respaldo correcto"
```

Prográmelo cada noche a las 2:30 con `crontab -e` (elija `nano` si lo pregunta) y agregue al final:

```
30 2 * * * bash /srv/infomat/deployment/respaldo.sh >> $HOME/respaldos/respaldo.log 2>&1
```

Se conservan los últimos 14 días en `/home/infomat/respaldos`. **Copie respaldos fuera del
servidor** de vez en cuando; si el VPS se pierde, los que están dentro se pierden con él:

```
PS> scp -r infomat@IP_DEL_VPS:respaldos C:\Respaldos\InfoMat
```

Revise también si su plan de Hostinger incluye copias automáticas del VPS (hPanel → VPS → Backups).

## 11. Actualizar el sitio después de cambios

Cuando suba cambios a GitHub:

```
PS> ssh infomat@IP_DEL_VPS
bash /srv/infomat/deployment/actualizar.sh
```

El script descarga los cambios, instala dependencias nuevas, aplica las migraciones y reinicia
la aplicación.

## 12. Tareas de administración

| Tarea | Comando (en el servidor) |
|---|---|
| Ver si la aplicación está en marcha | `systemctl status infomat` |
| Ver errores recientes | `journalctl -u infomat -n 100` |
| Reiniciar la aplicación | `sudo systemctl restart infomat` |
| Restablecer una contraseña | `cd /srv/infomat && FLASK_CONFIG=production venv/bin/flask --app run reset-password directora` |
| Crear otro usuario | `cd /srv/infomat && FLASK_CONFIG=production venv/bin/flask --app run create-user NOMBRE` |
| Instalar actualizaciones de seguridad | `sudo apt update && sudo apt upgrade -y` |

Ubuntu instala por su cuenta las actualizaciones de seguridad (`unattended-upgrades`), pero conviene
entrar una vez al mes y ejecutar el último comando.

## 13. Enlazar desde GitHub Pages

En `docs/index.html`, cambie los dos enlaces `acceso.html` por `https://cebaguasblancas.tech/auth/login`.
Así, el botón *Acceso Administrativo* de la página de GitHub lleva al login real.

---

## Si algo falla

| Síntoma | Causa probable |
|---|---|
| `502 Bad Gateway` | La aplicación no está en marcha: `journalctl -u infomat -n 50` |
| El login vuelve a pedir usuario sin mostrar error | Está entrando por `http://`: use `https://` (paso 9) |
| `413 Request Entity Too Large` al subir una imagen | Falta `client_max_body_size` en nginx (paso 8) |
| La portada se ve sin estilos | La ruta de `/static/` en nginx no coincide con `/srv/infomat/app/static/` |
| `Access denied for user 'matricula_app'` | La contraseña del `.env` no coincide con la del paso 5 |
| certbot no puede validar el dominio | El DNS todavía no apunta a la IP (paso 2): compruébelo con `ping cebaguasblancas.tech` |
