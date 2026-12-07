"""Excepciones propias de MILLIKAN."""


class UserError(ValueError):
    """Aviso esperado para la persona usuaria (selección vacía, tramo inválido, archivo dañado).

    Es subclase de ValueError para no romper el contrato de archive.load; App.run solo
    muestra como aviso este tipo, y el resto de excepciones van a errores.log.
    """
