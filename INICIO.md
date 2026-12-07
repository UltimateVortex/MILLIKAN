# Inicio rápido — Windows x64

1. Descargue el kit de la edición científica.
2. Extraiga todos los archivos en una carpeta nueva, de ruta corta y con permiso de escritura (por ejemplo, `%USERPROFILE%\MILLIKAN`). Evite rutas muy profundas: Windows PowerShell puede fallar al extraer nombres largos. Si la extracción muestra errores, no ejecute el preparador; extraiga de nuevo en otra carpeta corta.
3. Con Internet conectado, abra `Preparar.cmd` con doble clic, sin elevar privilegios.
4. El preparador descarga y verifica los paquetes originales. Al finalizar, muestra la ruta de la carpeta MILLIKAN preparada, dentro de una carpeta vecina `MILLIKAN_preparado_*`.
5. Abra `MILLIKAN.cmd` dentro de esa carpeta MILLIKAN. En los siguientes usos no necesita ejecutar `Preparar.cmd` ni conectarse a Internet.
6. Seleccione la experiencia guiada o el laboratorio libre. F11 permite alternar la pantalla completa.

No necesita instalar Git ni Python en el sistema. El kit no incluye los binarios de estas dependencias: los obtiene de sus distribuidores originales durante la preparación. Requiere Windows x64, Windows PowerShell 5.1 y acceso HTTPS durante ese paso. La preparación conserva archivos temporales y las descargas originales; no instala componentes globales. No redistribuya la carpeta ensamblada sin comprobar las licencias aplicables. Si su equipo no dispone de un componente del sistema requerido o un controlador gráfico compatible, consulte las notas de la publicación. No desactive las protecciones de seguridad de Windows.

## Compatibilidad

La ejecución se ha comprobado en un equipo Windows x64. No se ha certificado la compatibilidad con todas las configuraciones de Windows. El lanzador es `MILLIKAN.cmd`; no es un instalador ni un ejecutable firmado.

## Datos y desinstalación

Por defecto, los datos se guardan en `%USERPROFILE%\MillikanLabScientific`. Una variable de entorno `MILLIKAN_DATA` explícita puede cambiar este destino.

Para retirar el programa, elimine su carpeta extraída. Conserve una copia de sus sesiones y exportaciones antes de eliminar cualquier carpeta de datos.

Si el programa no inicia, consulte `inicio-error.txt` en la carpeta de datos, si existe. No publique sesiones personales ni información privada al comunicar un error.
