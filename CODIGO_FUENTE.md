# Código fuente

El código científico publicado corresponde a la edición 1.0.0. No requiere acceso al entorno de desarrollo privado.

El punto de entrada es `inicio.py`. El código y los recursos se deben conservar en su estructura relativa de carpetas. La aplicación se validó con CPython 3.12.10 x64 en Windows.

Dependencias de la edición comprobada:

- pygame-ce 2.5.8
- NumPy 2.5.5
- ModernGL 5.13.0
- glcontext 3.1.0

Para preparar un entorno de desarrollo independiente, utilice Python 3.12 de 64 bits y un entorno virtual. Instale las dependencias exactas con `python -m pip install -r requirements-scientific.txt`, y ejecute `python inicio.py` desde la raíz del código. La ruta alternativa con entorno virtual debe comprobarse antes de anunciarla como soportada.

El kit de preparación obtiene un entorno embebido desde Python.org y PyPI, con bibliotecas separadas del código. El entorno virtual mencionado arriba es una alternativa de desarrollo todavía no validada. No copie carpetas de datos o preferencias privadas al repositorio.

La documentación matemática está en `documentacion/modelo_fisico/`. Consulte los avisos de terceros y el código fuente correspondiente de las bibliotecas que lo requieran.

El archivo requirements.txt preexistente no es la lista completa de dependencias; use requirements-scientific.txt.
