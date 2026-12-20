# Sistema de inventario y ventas — Pernocentro Enmanuel

Aplicación de escritorio para un negocio de pernos, tuercas, tornillos y arandelas.
Esta especificación es la única fuente de verdad: debe coincidir con los informes FPE entregados.

## Reglas para el asistente
- Sigue esta especificación al pie de la letra. NO cambies lenguaje, base de datos, nombres de tablas, módulos ni pantallas.
- NO agregues funciones que no estén aquí.
- Trabaja un módulo a la vez y toca solo los archivos que se pidan.
- Código simple, con comentarios breves en español. Interfaz y mensajes en español.
- Nombres de tablas y campos en español, minúsculas y con guion bajo.
- Al terminar cada módulo, indica el comando exacto para probarlo.

## Tecnología (declarada en los informes)
- Python 3 con entorno virtual (venv).
- Interfaz: PySide6 (en los informes figura como "PyQt/PySide").
- Base de datos: SQLite 3 con el módulo estándar `sqlite3`. Archivo: `pernocentro.db`.
- Contraseñas: `bcrypt` (nunca en texto plano).
- Empaquetado final: PyInstaller (`--onefile --windowed`).
- Para revisar la base: DB Browser for SQLite (solo verificación manual).

## Arquitectura por capas
```
main.py
requirements.txt
datos_prueba.py
app/
  data/    conexion.py, esquema.sql, inicializar.py, usuarios_repo.py,
           productos_repo.py, ventas_repo.py, reportes_repo.py
  logic/   auth.py, permisos.py, inventario_service.py, ventas_service.py,
           backup_service.py
  ui/      login.py, menu_principal.py, inventario.py, ventas.py,
           historial_ventas.py, reportes.py, usuarios.py, respaldo.py
```
- `ui` solo muestra y recoge datos; las reglas viven en `logic`; el SQL vive en `data`.
- Los permisos se validan en `logic` y además se ocultan los botones en `ui`.

## Base de datos (6 tablas)
- **usuarios**: id, nombre_usuario (único), nombre_completo, contrasena_hash, rol ('admin' | 'vendedor'), activo (1/0), fecha_creacion.
- **productos**: id, codigo (único), nombre, categoria, medida, stock, stock_minimo, precio_compra, precio_venta, activo (1/0).
- **ventas** (cabecera): id, fecha, usuario_id → usuarios, total.
- **detalle_venta**: id, venta_id → ventas, producto_id → productos, cantidad, precio_unitario, subtotal.
- **movimientos_inventario**: id, producto_id → productos, tipo ('entrada' | 'salida'), cantidad, fecha, usuario_id → usuarios, referencia (texto opcional, ej. "venta 12").
- **historial_respaldos**: id, fecha, usuario_id → usuarios, accion ('copia' | 'restauracion'), ruta.
- Activar `PRAGMA foreign_keys = ON` en cada conexión.
- Primer inicio: crear el usuario `admin` (contraseña inicial `admin123`, con hash bcrypt).
- `datos_prueba.py`: 15 productos de ejemplo (pernos, tuercas, tornillos, arandelas) y un usuario `vendedor` / `vendedor123`. Solo para pruebas.

## Roles y permisos
| Acción | admin | vendedor |
|---|---|---|
| Registrar venta | sí | sí |
| Consultar stock | sí | sí |
| Registrar producto nuevo | sí | sí |
| Registrar entrada de stock | sí | sí |
| Editar o eliminar producto | sí | no |
| Historial de ventas | sí | no |
| Reportes | sí | no |
| Gestión de usuarios | sí | no |
| Copia de seguridad y restauración | sí | no |

Eliminar un producto = baja lógica (`activo = 0`), para no romper `detalle_venta`.

## Pantallas
1. **Login**: usuario y contraseña, valida campos vacíos, verifica con bcrypt, rechaza usuarios inactivos y recupera el rol.
2. **Menú principal**: muestra solo las opciones permitidas por el rol.
3. **Inventario**: formulario de registro (código, nombre, categoría, medida, stock, stock mínimo, precios), tabla de listado, búsqueda rápida por código o nombre, entrada de stock y resaltado de productos con `stock <= stock_minimo`.
4. **Ventas**: búsqueda de producto, cantidad, tabla de la venta y total.
5. **Historial de ventas** (admin): filtros por fecha y por usuario.
6. **Reportes** (admin), 4 pestañas: ventas por periodo, productos más vendidos (filtros por fecha y categoría), ganancias por periodo, stock crítico.
7. **Usuarios** (admin): crear, desactivar/activar, cambiar rol y restablecer contraseña.
8. **Respaldo** (admin): copia, restauración y historial.

## Reglas de negocio
- **Venta**: UNA transacción que guarda `ventas` y `detalle_venta`, descuenta el stock y registra movimientos 'salida' con el usuario. Si algo falla, rollback.
- Validar: cantidad > 0, venta con al menos un producto y stock suficiente. Si un producto se repite en la misma venta, sumar sus cantidades antes de validar.
- Totales con 2 decimales (redondear una sola vez, al final).
- **Atajos en Ventas**: Enter = agregar producto, F2 = ir a la búsqueda, F10 = confirmar venta, Supr = quitar producto de la venta.
- **Ganancia** = suma de (precio_unitario − precio_compra) × cantidad, usando el precio_compra del producto.
- **Último admin**: no se puede desactivar ni quitar el rol al último administrador activo.
- **Copia de seguridad**: API `backup` de sqlite3, archivo `pernocentro_AAAA-MM-DD_HH-MM.db`, verificar con `PRAGMA integrity_check`, registrar en `historial_respaldos`.
- **Restauración**: validar que sea SQLite con las 6 tablas, pedir confirmación, guardar copia previa de la base actual, cerrar la conexión, reemplazar el archivo, registrar en `historial_respaldos` (ya en la base restaurada) y avisar que se reinicie la app.
- **PyInstaller**: la ruta de `pernocentro.db` debe quedar junto al `.exe` (usar `sys.executable` cuando `sys.frozen` sea verdadero).

## Orden de módulos
1. Base de datos  2. Login y roles  3. Inventario  4. Ventas  5. Historial y reportes  6. Usuarios  7. Respaldo  8. Cierre (revisión, manual, ejecutable)
