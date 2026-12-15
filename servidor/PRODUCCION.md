# Bienvenida de GEMA · Puesta en producción

Documento para Infraestructura. Describe cómo instalar la web de GEMA con su bienvenida de clientes nuevos
(`gema.geneos.com.ar/bienvenida/`) en el servidor de GENEOS. No contiene credenciales: todas van en el archivo
`servidor/.env` del servidor (nunca en el repositorio).

Funcionamiento y diseño: [LEEME.md](LEEME.md).

## 1. Arquitectura

```
                         Navegador del cliente
                                  │  https://gema.geneos.com.ar (un solo dominio)
                                  ▼
                    nginx (o el proxy que use GENEOS)
   ├─ /                          archivos fijos de la web (landing)            ← público
   ├─ /bienvenida/               página de bienvenida (archivos fijos)         ← público
   ├─ /bienvenida/planillas/     planillas modelo vacías                       ← público
   ├─ /api/bienvenida/           → gunicorn (servidor/, Django)                ← público
   ├─ /bienvenida/descargas/     → gunicorn (ZIP para GENEOS)                  ← público
   └─ /servidor/, /.git/, /.github/, archivos ocultos                          ← BLOQUEADOS (404)

   servidor/ (Django) ── base de datos + carpeta privada de archivos (BIENVENIDA_DATOS_DIR, fuera de la web) + SMTP
```

- La web sigue siendo HTML fijo: nginx la entrega directamente desde la carpeta del repositorio.
- El único programa es `servidor/` (Django, sin panel de administración). Atiende solo la API y la descarga del ZIP.
- Página, API y correos usan el mismo dominio: no hace falta CORS y la cookie de sesión es del propio sitio.
- La página trae en `bienvenida/assets/entorno.js` la dirección relativa de la API (`/api/bienvenida/gema/`).
  Si la API no responde (por ejemplo, si la web se publica en GitHub Pages), muestra un aviso con WhatsApp.

## 2. Qué está verificado y qué hay que definir

| Verificado en el repositorio | A definir con Infraestructura |
|---|---|
| `servidor/` está pensado para producción: con `DEBUG=0` exige `SECRET_KEY` y `BIENVENIDA_DATOS_DIR`, usa cookies seguras, toma todo de variables de entorno y admite PostgreSQL (`DB_*`) y SMTP (`EMAIL_*`). | Servidor y usuario del sistema donde corre. |
| Dependencias mínimas: Django y Pillow (`servidor/requirements.txt`). Existe `config/wsgi.py`. No hay Dockerfile. | Cómo se sirve (gunicorn + nginx propuesto) y quién lo mantiene. |
| La web también tiene un workflow de GitHub Pages (ejecución manual) que **excluye** `servidor/`. | DNS de `gema.geneos.com.ar` al servidor de GENEOS (hoy apunta a una landing vieja). |
| El circuito no necesita servicios externos nuevos: base de datos, disco y SMTP. | Casilla info@geneos.com.ar: permiso de envío desde el SMTP, SPF y DKIM. |

## 3. Requisitos

- Linux con Python 3.12 o más nuevo, `git`, nginx (o equivalente) con HTTPS.
- Disco persistente para `BIENVENIDA_DATOS_DIR` (hasta unos 20 MB por solicitud).
- Salida SMTP autenticada.
- Límite de tamaño de pedidos en el proxy de al menos 16 MB (las planillas llegan hasta 15 MB).

## 4. Instalación

```bash
git clone <repositorio gema-web> /srv/gema-web
cd /srv/gema-web/servidor
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt gunicorn   # + psycopg[binary] si es PostgreSQL
cp .env.example .env            # completar (sección 6); permisos 600
mkdir -p /srv/gema-bienvenida/datos && chmod 700 /srv/gema-bienvenida/datos
.venv/bin/python manage.py migrate
.venv/bin/python manage.py check --deploy
.venv/bin/gunicorn config.wsgi --bind 127.0.0.1:8010 --workers 3 --timeout 120   # como servicio (systemd o similar)
```

Actualizar: `git pull`, `migrate` y reiniciar gunicorn. Los cambios de la web (HTML) se ven sin reiniciar.

## 5. nginx (ejemplo)

```nginx
server {
    server_name gema.geneos.com.ar;
    root /srv/gema-web;
    client_max_body_size 16m;

    # Nunca publicar el programa, el repositorio ni archivos ocultos
    location ^~ /servidor/ { return 404; }
    location ~ /\.            { return 404; }

    # Enlaces fijos por plan: la misma página de bienvenida
    location ~ ^/bienvenida/(basico|plus)/?$ { try_files /bienvenida/index.html =404; }

    location /api/bienvenida/       { proxy_pass http://127.0.0.1:8010; include proxy_params;
                                      proxy_set_header X-Forwarded-Proto $scheme; }
    location /bienvenida/descargas/ { proxy_pass http://127.0.0.1:8010; include proxy_params;
                                      proxy_set_header X-Forwarded-Proto $scheme; }

    location / { try_files $uri $uri/ =404; }
    error_page 404 /404.html;
    # + certificado HTTPS (por ejemplo, certbot) y redirección de http a https
}
```

## 6. Variables de entorno (`servidor/.env`)

| Variable | Valor en producción |
|---|---|
| `DEBUG` | `0` |
| `SECRET_KEY` | clave larga y aleatoria (no compartir) |
| `ALLOWED_HOSTS` | `gema.geneos.com.ar` |
| `CSRF_TRUSTED_ORIGINS` | `https://gema.geneos.com.ar` |
| `BIENVENIDA_URL_SITIO` | `https://gema.geneos.com.ar` |
| `BIENVENIDA_DATOS_DIR` | carpeta privada fuera de la web, por ejemplo `/srv/gema-bienvenida/datos` |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_USE_TLS` | datos del SMTP |
| `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD` | credenciales del SMTP (no compartir) |
| `BIENVENIDA_REMITENTE` | `GEMA \| GENEOS <info@geneos.com.ar>` (valor por defecto) |
| `BIENVENIDA_DESTINATARIOS` | `info@geneos.com.ar` (valor por defecto; varios, separados por coma) |
| `BIENVENIDA_RESPONDER_A` | `info@geneos.com.ar` (valor por defecto) |
| `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | solo con PostgreSQL (si no, SQLite dentro de `BIENVENIDA_DATOS_DIR`) |
| Plazos y límites | ver `.env.example` |

## 7. SMTP e info@geneos.com.ar

- El SMTP tiene que permitir enviar **como** `info@geneos.com.ar` (si no lo permite, usar un remitente que sí, por ejemplo
  `no-responder@geneos.com.ar`, y dejar `BIENVENIDA_RESPONDER_A=info@geneos.com.ar`).
- DNS del dominio: **SPF** que incluya al SMTP, **DKIM** y, si es posible, **DMARC**. Sin esto, los enlaces de acceso caen en spam.
- info@geneos.com.ar recibe los relevamientos, es la única dirección autorizada para pedir enlaces del ZIP y recibe las respuestas
  de los clientes.

## 8. Datos privados y permisos

- `BIENVENIDA_DATOS_DIR` **fuera** de `/srv/gema-web` (la carpeta que sirve nginx). Contiene la base SQLite (`bienvenida.sqlite3`)
  y los archivos de los clientes (`archivos/`, una subcarpeta aleatoria por solicitud).
- Dueño: el usuario de gunicorn. Permisos: carpeta `700`, archivos `600`. `servidor/.env` también `600`.
- Las planillas modelo vacías no están ahí: son públicas y viven en la web (`bienvenida/planillas/`).

## 9. Tareas programadas

```cron
# Avisos por correo que fallaron (la página también los reintenta cuando hay movimiento)
*/15 * * * *  cd /srv/gema-web/servidor && .venv/bin/python manage.py bienvenida_reintentar >> /srv/gema-bienvenida/cron.log 2>&1
# Plazos de conservación: enlaces y sesiones vencidos, borradores abandonados y archivos viejos
30 3 * * *    cd /srv/gema-web/servidor && .venv/bin/python manage.py bienvenida_limpiar >> /srv/gema-bienvenida/cron.log 2>&1
```

Además: renovación del certificado HTTPS y actualización periódica de dependencias.

## 10. Copias de seguridad

- Diaria: `BIENVENIDA_DATOS_DIR` completo (o el volcado de PostgreSQL más la carpeta `archivos/`).
- Copias cifradas y con acceso restringido: contienen datos de clientes.
- Probar una restauración antes de compartir el enlace con clientes reales.

## 11. Recuperación ante errores

| Situación | Qué hacer |
|---|---|
| Falló un correo (SMTP caído) | La solicitud ya está guardada. Se reintenta sola; `manage.py bienvenida_reintentar` muestra los pendientes y el error. |
| Se borró el relevamiento de info@ | `manage.py bienvenida_reenviar --listar --buscar <empresa o correo>` y `manage.py bienvenida_reenviar GEMA-000123`. |
| Venció el enlace del ZIP | Desde la página de descarga, pedir uno nuevo con info@geneos.com.ar. |
| El cliente no recibe el enlace | Revisar spam, SPF/DKIM y el registro del SMTP. Puede pedir otro desde la página. |
| La página dice «La configuración en línea todavía no está disponible» | nginx no está pasando `/api/bienvenida/` a gunicorn, o gunicorn no corre. |
| «No pudimos conectarnos» | gunicorn no responde o devuelve error: revisar su registro. |
| Pérdida del servidor | Restaurar `BIENVENIDA_DATOS_DIR` desde la copia, `migrate`, y verificar con la sección 12. |

## 12. Pruebas después de publicar

1. `https://gema.geneos.com.ar/servidor/manage.py`, `/servidor/.env`, `/.git/config` y `/dev/correos/` responden 404.
2. `https://gema.geneos.com.ar/bienvenida/basico/` y `/bienvenida/plus/` muestran el ingreso de correo con la etiqueta de su plan
   (no el aviso de «no disponible»).
3. Pedir un enlace con un correo propio: llega a la bandeja de entrada (no a spam), remitente «GEMA | GENEOS», logos visibles.
4. Entrar, completar, subir un logo y una planilla, «Guardar y salir», volver a entrar desde el celular con otro enlace: todo recuperado.
5. Enviar: info@geneos.com.ar recibe el relevamiento; el cliente, la confirmación. Responder el relevamiento le escribe al cliente.
6. Descargar el ZIP desde el correo: trae el resumen y los archivos con nombres ordenados.
7. Volver a abrir la bienvenida con el mismo correo: «Ya recibimos tu información», sin poder editar.
8. Borrar la solicitud de prueba:
   `manage.py shell -c "from bienvenida.models import Solicitud; Solicitud.objects.filter(email='<correo de prueba>').delete()"`
   y su carpeta en `BIENVENIDA_DATOS_DIR/archivos/`.

## 13. Checklist antes de compartir el enlace con un cliente real

- [ ] `gema.geneos.com.ar` apunta al servidor de GENEOS, con HTTPS
- [ ] nginx bloquea `/servidor/` y archivos ocultos (prueba 1 de la sección 12)
- [ ] `servidor/.env` con `DEBUG=0`, `SECRET_KEY` propia, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS`, `BIENVENIDA_URL_SITIO`
- [ ] `BIENVENIDA_DATOS_DIR` fuera de la web, permisos 700, incluida en la copia diaria con una restauración probada
- [ ] `manage.py check --deploy` sin advertencias críticas
- [ ] SMTP funcionando, remitente info@geneos.com.ar autorizado, SPF y DKIM publicados
- [ ] Tareas programadas `bienvenida_reintentar` y `bienvenida_limpiar` activas
- [ ] Las cuatro planillas modelo oficiales en `bienvenida/planillas/` y descargables desde el paso 2
- [ ] Pruebas de la sección 12 completas, con la solicitud de prueba borrada
- [ ] Datos pendientes del equipo GEMA confirmados (ver [LEEME.md](LEEME.md#pendientes-de-confirmación-con-el-equipo-de-gema))
