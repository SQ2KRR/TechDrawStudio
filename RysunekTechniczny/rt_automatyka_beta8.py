"""Automat nie zmienia jawnej orientacji, formatu ani podziałki użytkownika."""

def blad_ukladu(e):
    return isinstance(e, ValueError) and str(e).startswith(('Żaden format A4/A3 w obu orientacjach', 'Nie znaleziono układu:')) and ('nie mieści' in str(e) or 'nie mieszczą' in str(e))


def analizuj_z_odzyskiem(analizuj, ustawienia):
    # Dobór zalecanej podziałki jest już częścią planowania. Nie ponawiaj
    # analizy z innymi ustawieniami bez decyzji użytkownika.
    return analizuj(ustawienia), ustawienia, ''
