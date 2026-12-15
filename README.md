# GEMA · sitio comercial

Landing comercial completa de **GEMA**, producto de la Cooperativa GENEOS.
Dominio previsto: **a definir**. Todavía **no está publicada**.

Es un sitio estático e independiente: no depende de archivos ni rutas del sitio de GENEOS.
Las rutas son relativas, así que funciona en la raíz de un dominio, en una subcarpeta
o con un servidor local.

## Estructura

- `index.html`: la landing completa (hero, cómo funciona, módulos, planes y precios, preguntas frecuentes, formulario de demo).
- `assets/css/`: `styles.css` (base visual de GENEOS), `product.css` (componentes de producto y temas de color) y `site.css` (header y footer propios).
- `assets/js/`: `main.js` (menú móvil, marquesina de logos), `product.js` (formulario de demo por WhatsApp y preguntas frecuentes) y `site.js` (cierra el menú móvil al elegir una opción).
- `assets/img/`, `assets/descargas/`: solo las imágenes y archivos que usa la página.
- `404.html`, `robots.txt`.
- `.github/workflows/pages.yml`: publicación en GitHub Pages (se ejecuta a mano; no publica `servidor/`).
- `bienvenida/` y `servidor/`: bienvenida de clientes nuevos (ver abajo).

## Bienvenida de clientes nuevos (`/bienvenida/`)

Página para que los clientes nuevos carguen los datos de su taller antes de la implementación. Un enlace por plan: `/bienvenida/basico/` y `/bienvenida/plus/`. No aparece en el menú
ni en el footer. Necesita el programa de la carpeta `servidor/` (guarda los datos, manda los correos y arma el ZIP),
así que funciona completa solo cuando la web está en el servidor de GENEOS; en GitHub Pages muestra un aviso con WhatsApp.

Para verla en la computadora:

```bash
cd ~/Documents/gema-web/servidor && ./iniciar.sh
```

y abrir <http://localhost:8000/bienvenida/basico/> o <http://localhost:8000/bienvenida/plus/> (vista previa de todas las pantallas: <http://localhost:8000/dev/bienvenida/preview/>).
Funcionamiento: [servidor/LEEME.md](servidor/LEEME.md) · Instalación en el servidor: [servidor/PRODUCCION.md](servidor/PRODUCCION.md).

## Cómo se genera

Este sitio se genera desde la carpeta `GENEOS WEB/tools/sitios-comerciales/`. Los datos comerciales y de contacto
se editan en un solo lugar (`data/contacto.json` y, para GERP, `data/gerp.json`) y se vuelve a exportar:

```bash
cd ~/Documents/"GENEOS WEB" && python3 build.py && python3 tools/sitios-comerciales/export.py gema
```

Editar a mano los `index.html` funciona, pero la próxima exportación pisa esos cambios.

## Ver localmente

```bash
python3 -m http.server 8000
```

y abrir http://localhost:8000/ (para la bienvenida, usar `servidor/iniciar.sh`: ver arriba).

## Editar

- Textos, precios, módulos y contacto: en `tools/sitios-comerciales/data/` (ver «Cómo se genera»).
- Colores del header: `assets/css/site.css`, bloque `.pp-theme-gema` (variables `--hd-*`).
- Colores del producto: `assets/css/product.css`, bloque `.pp-theme-gema`.
- Formulario de demo: arma un mensaje de WhatsApp al +54 9 249 452-1418 (`assets/js/product.js`). Cuando exista un backend, cambiar el `action` del formulario.

## Publicar (cuando se decida)

1. Crear un repositorio nuevo (por ejemplo `gema-web`) y subir esta carpeta.
2. En el repositorio: Settings → Pages → Source: **GitHub Actions**, y ejecutar el workflow "Publicar en GitHub Pages" desde la pestaña Actions.
3. Revisar el sitio en la dirección de prueba de GitHub Pages. Mientras sea de prueba, cambiar en `index.html` el meta `robots` a `noindex, nofollow`.
4. Para usar a definir: crear un archivo `CNAME` con el dominio, cargar el dominio en Settings → Pages → Custom domain y apuntar el DNS a GitHub Pages (registros A a 185.199.108.153, 185.199.109.153, 185.199.110.153 y 185.199.111.153, o un CNAME de `www` a `<usuario>.github.io`). **Esto reemplaza la web que hoy esté publicada en ese dominio: hacerlo solo al lanzar.**
5. Volver `robots` a `index, follow` y dar de alta el dominio en Google Search Console con `sitemap.xml`.

## Dominio pendiente

Al definir el dominio de GEMA: agregar en `index.html` el `<link rel="canonical">` y el `og:url`,
completar la línea `Sitemap:` de `robots.txt` y crear `sitemap.xml`.
