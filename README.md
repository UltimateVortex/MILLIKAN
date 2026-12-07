# MILLIKAN — Scientific Edition

MILLIKAN es un laboratorio virtual interactivo del experimento de la gota de aceite, orientado al estudio de la cuantización de la carga eléctrica.

El proyecto integra simulación física, instrumentación virtual, medición experimental, reconstrucción de cargas, análisis estadístico y métodos espectrales.

Su propósito es facilitar la exploración y comprensión de los fenómenos físicos mediante una experiencia experimental accesible, sin pretender sustituir el trabajo en un laboratorio real.

MILLIKAN es gratuito y de código abierto.

No duden en explorar, cuestionar, modificar, ampliar o mejorar su código. Toda contribución que favorezca el aprendizaje, el rigor científico y la difusión del conocimiento es bienvenida.

## Edición científica 1.0.0

- Banco experimental tridimensional y ocular de medición.
- Laboratorio libre y experiencia guiada.
- Control de voltaje, polaridad, ionización y tiempo de simulación.
- Medición manual, asistida y rastreo de gotas.
- Reconstrucción de radio y carga, análisis estadístico y espectral.
- Sesiones experimentales y exportación de datos e informes.

La edición científica no incluye los estudios de producción audiovisual, las presentaciones ni los editores internos.

## Distribución

La edición está destinada a Windows x64. Extraiga el kit completo en una ruta corta (por ejemplo, `%USERPROFILE%\MILLIKAN`) y ejecute `Preparar.cmd` una vez con Internet. El preparador obtiene las dependencias desde Python.org y PyPI y comprueba sus hashes SHA-256. Después puede iniciar `MILLIKAN.cmd` desde la carpeta preparada y trabajar sin conexión. Consulte [INICIO.md](INICIO.md). No ejecute directamente desde el ZIP.

El código fuente de la edición científica se proporciona por separado. Consulte [CODIGO_FUENTE.md](CODIGO_FUENTE.md) y la [documentación del modelo físico](documentacion/modelo_fisico/README.md).

## Alcance científico

Los resultados son simulados y dependen de las hipótesis físicas, parámetros, condiciones experimentales, métodos numéricos y selección de datos. Una estimación de la carga elemental no está garantizada para cualquier conjunto de mediciones; pueden existir ambigüedades de cuantización y sensibilidad al ruido.

## Licencia

El código propio de esta edición se ofrece bajo GNU GPL versión 3 o, a su elección, una versión posterior. Consulte [LICENSE](LICENSE) y [LICENCIA_DEL_PROYECTO.md](LICENCIA_DEL_PROYECTO.md). Los componentes de terceros conservan sus licencias respectivas; consulte [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md).

**Por amor a la ciencia :)**
