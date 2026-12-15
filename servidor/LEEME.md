# Bienvenida de clientes nuevos de GEMA

Circuito para comercializar GEMA sin documentos Word ni carpetas compartidas, y sin pantallas administrativas.

```
GENEOS vende → comparte gema.geneos.com.ar/bienvenida/ → el cliente ingresa su correo → recibe un enlace personal
→ completa los 3 pasos (se guarda solo) → revisa y envía → info@geneos.com.ar recibe el relevamiento + ZIP de archivos
→ el cliente recibe la confirmación → GENEOS sigue la implementación a mano
```

Puesta en producción (para Infraestructura): **[PRODUCCION.md](PRODUCCION.md)**.

## Dónde está cada parte

Todo vive en el repositorio de la web de GEMA y se publica en el mismo dominio (`gema.geneos.com.ar`).

| Parte | Carpeta | Qué hace |
|---|---|---|
| Página | `bienvenida/` | Bienvenida, acceso por correo, 3 pasos, resumen y confirmación. HTML, CSS y JavaScript fijos, como el resto de la web. |
| Planillas modelo | `bienvenida/planillas/` | Planillas oficiales vacías (públicas): `/bienvenida/planillas/`. |
| Servidor | `servidor/` | Programa Django chico: enlace de acceso, sesión, guardado, archivos, envío, correos y ZIP. Atiende solo `/api/bienvenida/` y `/bienvenida/descargas/`. **Nunca se publica como página.** |
| Correos | `servidor/bienvenida/correos.py`, `servidor/bienvenida/templates/bienvenida/correo/` | Acceso, relevamiento para GENEOS, confirmación al cliente y renovación de descarga. HTML y texto. |
| Descarga para GENEOS | `servidor/bienvenida/descargas.py` | Página `/bienvenida/descargas/`: ZIP con enlace temporal y renovación por correo. |
| Comandos | `manage.py bienvenida_limpiar`, `bienvenida_reintentar`, `bienvenida_reenviar` | Plazos de conservación, reintento de avisos y recuperación de una solicitud. |
| Desarrollo | `servidor/bienvenida/dev.py`, `servidor/dev/demo/` | Vista previa, buzón y demostración. Solo con `DEBUG=1`. |

La página no aparece en el menú, el footer ni el sitemap de la landing, y tiene `noindex`.
Si se publica en un hosting que solo entrega archivos fijos (GitHub Pages), muestra un aviso con WhatsApp en lugar del formulario.

## Probar en la computadora

```bash
cd ~/Documents/gema-web/servidor && ./iniciar.sh
```

La primera vez crea el entorno de Python (un par de minutos). Después abrí:

- <http://localhost:8000/> la web de GEMA completa
- <http://localhost:8000/bienvenida/> la bienvenida como la ve el cliente
- <http://localhost:8000/dev/bienvenida/preview/> todas las pantallas, correos y descargas con datos ficticios
- <http://localhost:8000/dev/correos/> buzón de prueba (los correos nunca salen de la computadora)
- <http://localhost:8000/bienvenida/demo/> demostración sin correo

Ctrl+C en la Terminal para cerrar.

### Circuito real paso a paso

1. En `/bienvenida/` escribí un correo cualquiera → «Enviarme enlace de acceso».
2. En `/dev/correos/` abrí «GEMA | Tu enlace de acceso…» → «Acceder a mi configuración».
3. Completá datos, subí un logo y una planilla, usá «Guardar y salir».
4. En otra ventana privada pedí otro enlace con el mismo correo: aparece la recuperación con todo lo cargado.
5. Enviá: en el buzón aparecen el relevamiento para info@geneos.com.ar y la confirmación al cliente.
6. Desde el relevamiento, «Descargar todos los archivos ZIP».

Para probar reenvíos sin esperar un minuto: `BIENVENIDA_REENVIO_SEGUNDOS=5` en `servidor/.env`.
Pruebas automáticas: `cd servidor && .venv/bin/python manage.py test bienvenida`.

## Correo institucional

| Correo | Para | Responder a |
|---|---|---|
| Enlace de acceso | Cliente | info@geneos.com.ar |
| Confirmación de recepción | Cliente | info@geneos.com.ar |
| Relevamiento finalizado | info@geneos.com.ar | Correo verificado del cliente |
| Renovación del enlace del ZIP | El correo institucional autorizado que lo pidió | info@geneos.com.ar |

Remitente: `GEMA | GENEOS <info@geneos.com.ar>`. Se cambia con `BIENVENIDA_REMITENTE`, `BIENVENIDA_DESTINATARIOS` y
`BIENVENIDA_RESPONDER_A`; para sumar destinatarios se agregan separados por coma. `BIENVENIDA_DESTINATARIOS` también define quién
puede pedir enlaces de descarga del ZIP. **En la computadora (`DEBUG=1`) los correos nunca salen**: quedan en el buzón local.

## Planillas modelo

Las planillas oficiales (vacías) están en `bienvenida/planillas/`:

| Archivo | Dónde se ofrece |
|---|---|
| `GEMA-Clientes.xlsx` | Paso 2 · Importar mis datos · Clientes |
| `GEMA-Matafuegos.xlsx` | Paso 2 · Importar mis datos · Matafuegos |
| `GEMA-Rubros-y-Marcas.xlsx` | Paso 2 · Importar mis datos · Rubros y marcas |
| `GEMA-Usuarios.xlsx` | Paso 2 · Agregar más usuarios (opcional, para quien tiene muchos) |
| `GEMA-Productos-y-Servicios.xlsx` | Paso 2 · Importar mis datos · Productos y servicios |

Tienen la identidad de GEMA (logo, naranja = obligatorio, azul = opcional, Titillium Web). El botón «Descargar planilla modelo»
se activa solo cuando el archivo está en la carpeta (lo informa el servidor); si falta, dice «Planilla modelo en preparación».
Los nombres se configuran en `bienvenida/assets/producto-gema.js`. En todas, la fila 3 es un ejemplo que no se importa:
los datos empiezan en la fila 4.

Las planillas **completadas por los clientes** nunca quedan en la web: van a la carpeta privada del servidor
(`BIENVENIDA_DATOS_DIR`) y solo se descargan con el enlace temporal de GENEOS.

## Plazos configurados

| Qué | Plazo | Variable |
|---|---|---|
| Enlace de acceso (un solo uso) | 30 minutos | `BIENVENIDA_ENLACE_MINUTOS` |
| Sesión en el navegador | 12 horas | `BIENVENIDA_SESION_HORAS` |
| Borrador sin enviar (sin cambios) | 90 días, después se borra con sus archivos | `BIENVENIDA_BORRADOR_DIAS` |
| Solicitudes enviadas (datos) | Sin vencimiento | — |
| Archivos de solicitudes enviadas | 180 días desde el envío | `BIENVENIDA_ARCHIVOS_DIAS` |
| Enlace de descarga del ZIP | 7 días, varios usos | `BIENVENIDA_DESCARGA_DIAS` |
| Reintentos de correos fallidos | Hasta 12 intentos (10, 20, 40, 80, 160 y 320 minutos y después cada 6 horas: unas 40 horas) | — |
| Pedidos de enlace | 1 cada 60 s y 5 por hora por correo; 20 por hora por conexión | `BIENVENIDA_REENVIO_SEGUNDOS`, `…_ENLACES_POR_HORA`, `…_PEDIDOS_POR_IP_HORA` |

Que venza el enlace o la sesión no toca el borrador: el cliente pide un enlace nuevo con el mismo correo y recupera todo,
desde cualquier dispositivo y días después.

## Si se borra el correo del relevamiento

La solicitud y sus archivos siguen en el servidor (dentro de los plazos). Desde el servidor:

```bash
.venv/bin/python manage.py bienvenida_reenviar --listar --buscar tandil   # buscar por empresa, correo o referencia
.venv/bin/python manage.py bienvenida_reenviar GEMA-000123                # reenviar el relevamiento con un enlace de ZIP nuevo
```

## Seguridad

- Enlace de acceso: token aleatorio de 256 bits, guardado como hash, 30 minutos, un solo uso. Va después de `#`
  (`/bienvenida/acceso/#…`) y se canjea recién al tocar «Acceder a mi configuración» (los antivirus de correo no lo gastan).
- La solicitud se crea recién cuando se verificó el correo. Una por correo. Cada sesión ve únicamente la suya.
- Sesión en una cookie `HttpOnly` propia, limitada a `/api/bienvenida/`; solo su hash en la base.
- Los pedidos que cambian datos tienen que venir de la propia web (`Origin`) y con `X-Requested-With`.
- Archivos: formato y contenido verificados, tamaño máximo, carpeta privada fuera de la web.
- Nada de la solicitud se guarda en el navegador.
- El servidor de desarrollo nunca entrega la carpeta `servidor/` ni archivos ocultos; en GitHub Pages `servidor/` se excluye.

## Pendientes de confirmación con el equipo de GEMA

No se inventaron reglas de negocio. Hasta confirmarlos, estos puntos quedan como están:

1. **«Número actual»**: ¿último número usado o próximo a emitir? (`significadoActual` en `producto-gema.js`; hoy el texto es neutro).
2. ~~Roles~~: confirmados (Admin de compañía, Operador y Cliente final, este último asociado por código de cliente).
3. Permisos concretos de cada rol (el formulario solo registra el rol; no crea permisos en GEMA).
4. ~~Planillas modelo~~: están las cinco.
5. Reglas de GEMA para nombres de usuario y numeración.
6. Formatos y tamaños de planillas admitidos (hoy XLSX, XLS y CSV hasta 15 MB; logo PNG o JPG hasta 5 MB).
7. Cómo identificar a un cliente del Plan Plus (hoy todas las solicitudes nuevas quedan como Plan Básico).
8. Texto de privacidad o consentimiento para los datos que carga el cliente.
9. Aprobación de los plazos de conservación.

Los datos de producto están en `servidor/bienvenida/productos.py` (servidor) y `bienvenida/assets/producto-gema.js` (página).
