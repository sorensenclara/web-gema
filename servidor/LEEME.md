# Bienvenida de clientes nuevos de GEMA

Circuito para comercializar GEMA sin documentos Word ni carpetas compartidas, y sin pantallas administrativas.

```
GENEOS vende → comparte gema.geneos.com.ar/bienvenida/ → el cliente ingresa su correo → recibe un enlace personal
→ completa los 3 pasos (se guarda solo) → revisa y envía → info@geneos.com.ar recibe el relevamiento + ZIP de archivos
→ el cliente recibe la confirmación → GENEOS sigue la implementación a mano
```

Puesta en producción (para Infraestructura): **[PRODUCCION.md](PRODUCCION.md)**.

## Un enlace por plan

| Plan | Enlace para compartir | Qué pide además del Básico |
|---|---|---|
| Básico | `gema.geneos.com.ar/bienvenida/basico/` | — |
| Plus | `gema.geneos.com.ar/bienvenida/plus/` | Información fiscal, facturación electrónica con ARCA (puntos de venta y certificado), planillas de saldos iniciales, almacenes y stock y proveedores, listas de precios adicionales y almacenes |

Los dos usan la misma página, los mismos tres pasos y el mismo circuito; el cliente no elige el plan. `/bienvenida/` sin plan
funciona como el Básico. El plan se guarda en la solicitud cuando se crea (al verificar el correo) y no cambia después: si la
misma persona entra desde el enlace del otro plan, sigue con su solicitud y la página le avisa que corresponde al plan
original y que, para cambiarlo, escriba a GENEOS. El asunto del correo a GENEOS dice el plan: `[GEMA BÁSICO]` o `[GEMA PLUS]`.

## Dónde está cada parte

Todo vive en el repositorio de la web de GEMA y se publica en el mismo dominio (`gema.geneos.com.ar`).

| Parte | Carpeta | Qué hace |
|---|---|---|
| Página | `bienvenida/` | Bienvenida, acceso por correo, 3 pasos, resumen y confirmación. HTML, CSS y JavaScript fijos, como el resto de la web. La misma página atiende `/bienvenida/basico/` y `/bienvenida/plus/`. |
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
- <http://localhost:8000/bienvenida/basico/> y <http://localhost:8000/bienvenida/plus/> la bienvenida de cada plan, como la ve el cliente
  (también <http://localhost:8000/dev/bienvenida/basico/> y <http://localhost:8000/dev/bienvenida/plus/>)
- <http://localhost:8000/dev/bienvenida/preview/> todas las pantallas, correos y descargas con datos ficticios, de los dos planes
- <http://localhost:8000/dev/correos/> buzón de prueba (los correos nunca salen de la computadora)
- <http://localhost:8000/bienvenida/basico/#demo> y <http://localhost:8000/bienvenida/plus/#demo> demostración sin correo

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

| Archivo | Básico | Plus | Dónde se ofrece |
|---|---|---|---|
| `GEMA-Clientes.xlsx` | Sí | Sí | Paso 2 · Importar mis datos |
| `GEMA-Saldos-Iniciales.xlsx` | — | Sí | Paso 2 · Importar mis datos (necesita la de clientes) |
| `GEMA-Matafuegos.xlsx` | Sí | Sí | Paso 2 · Importar mis datos (en el Plus, necesita la de clientes) |
| `GEMA-Rubros-y-Marcas.xlsx` | Sí | Sí | Paso 2 · Importar mis datos |
| `GEMA-Productos-y-Servicios.xlsx` | Sí | Sí | Paso 2 · Importar mis datos |
| `GEMA-Almacenes-y-Stock.xlsx` | — | Sí | Paso 2 · Importar mis datos (hojas Almacenes y Stock inicial) |
| `GEMA-Proveedores.xlsx` | — | Sí | Paso 2 · Importar mis datos |
| `GEMA-Usuarios.xlsx` | Sí | Sí | Paso 2 · Agregar más usuarios (opcional, para quien tiene muchos) |

En el Plus las importaciones se agrupan en «Clientes y matafuegos», «Productos y servicios» y «Administración y stock».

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
4. ~~Planillas modelo~~: están las ocho (cinco del Básico y tres más del Plus).
5. Reglas de GEMA para nombres de usuario y numeración.
6. Formatos y tamaños de planillas admitidos (hoy XLSX, XLS y CSV hasta 15 MB; logo PNG o JPG hasta 5 MB).
7. Cómo identificar a un cliente del Plan Plus (hoy todas las solicitudes nuevas quedan como Plan Básico).
8. Texto de privacidad o consentimiento para los datos que carga el cliente.
9. Aprobación de los plazos de conservación.

Plan Plus (decisiones abiertas):

10. **Certificado digital**: el formulario se puede enviar sin haberlo gestionado; queda como «pendiente de coordinación con
    GENEOS» y la página aclara que la facturación se habilita recién cuando esté autorizado. Confirmar que ese es el circuito.
11. **Cliente asociado a un usuario externo**: la ficha Word pide la razón social; la planilla de usuarios y el formulario piden
    el código de cliente (decisión ya tomada: código). Actualizar la ficha.
12. **Stock inicial**: la ficha dice que va en la planilla de productos; la planilla de productos no tiene esa columna y existe la
    planilla Almacenes y stock (hoja Stock inicial). El formulario usa la planilla Almacenes y stock.
13. **Planilla de usuarios**: tiene menos datos que el formulario (no tiene «¿Es admin?» porque sale del rol). Sin cambios.
14. **Almacén principal**: el formulario permite marcar más de uno como principal (no se inventó la regla). Confirmar si debe ser uno solo.
15. **Condición frente al IVA de la empresa**: se usan las mismas opciones que las planillas (Responsable Inscripto, Monotributista,
    Exento, Consumidor Final). Confirmar si «Consumidor Final» corresponde para un taller.
16. **Datos fiscales obligatorios**: la ficha marca todo el paso 1 como obligatorio, incluido Ingresos Brutos. Confirmar.
17. **Matafuegos sin la planilla de clientes**: en el Plus no se puede enviar; en el Básico solo se avisa (se mantuvo como estaba).

Los datos de producto están en `servidor/bienvenida/productos.py` (servidor) y `bienvenida/assets/producto-gema.js` (página).
