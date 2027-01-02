from whitenoise.storage import CompressedManifestStaticFilesStorage


class LenientCompressedManifestStorage(CompressedManifestStaticFilesStorage):
    """Manifest storage yang tidak gagal bila CSS merujuk font yang tidak dibundel.

    Font Awesome menyertakan referensi .ttf/.woff selain .woff2, sementara
    proyek hanya membundel .woff2. Referensi yang tidak ada dibiarkan apa
    adanya; browser tetap memakai .woff2.
    """

    def hashed_name(self, name, content=None, filename=None):
        try:
            return super().hashed_name(name, content=content, filename=filename)
        except ValueError:
            return name

    def stored_name(self, name):
        """Jangan bikin seluruh situs 500 bila manifest belum lengkap.

        Bila entri tidak ditemukan (mis. collectstatic belum jalan setelah
        deploy), kembalikan nama asli agar aset tetap dilayani dari
        /static/<nama> oleh Nginx/WhiteNoise.
        """
        try:
            return super().stored_name(name)
        except ValueError:
            return name
