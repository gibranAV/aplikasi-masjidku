from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.core.mail import send_mail
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import platform_admin_required, permission_in
from accounts.models import Role, User
from accounts.permissions import can_edit, permission_level

from .forms import AnnouncementForm, DocumentArchiveForm, GalleryForm, MasjidForm
from .models import Announcement, DocumentArchive, Invitation, Masjid, MasjidGallery, MasjidUnit, Membership


def _require_edit(request, masjid):
    if permission_level(request.user, "mosque.edit_profile", masjid) != "full":
        raise PermissionDenied("Anda tidak punya izin untuk mengubah data ini.")


def _require_member(request, masjid):
    """Halaman internal hanya untuk pengurus/petugas aktif masjid itu.

    Jamaah (pendaftar mandiri) tidak termasuk pengurus sehingga ditolak; mereka
    memakai menu read-only di dasbor (jadwal, Jumat, pengumuman publik, kajian, khutbah).
    """
    if request.user.is_platform_admin:
        return
    if not masjid.anggota.filter(user=request.user, status="aktif").exclude(peran=Role.JAMAAH).exists():
        raise PermissionDenied("Anda bukan pengurus masjid ini.")


def list_masjids(request):
    if not request.user.is_authenticated:
        return redirect("accounts:login")
    if request.user.is_platform_admin:
        masjids = Masjid.objects.all()
    else:
        masjids = Masjid.objects.filter(
            anggota__user=request.user, anggota__status="aktif"
        ).distinct()
    return render(request, "mosques/list.html", {"masjids": masjids})


@platform_admin_required
def create_masjid(request):
    if request.method == "POST":
        form = MasjidForm(request.POST, request.FILES)
        if form.is_valid():
            masjid = form.save()
            MasjidUnit.objects.create(masjid=masjid, nama="Badan Wakaf", deskripsi="Unit wakaf default milik masjid")
            messages.success(request, "Masjid baru berhasil dibuat.")
            return redirect("platforms:mosque_detail", pk=masjid.pk)
    else:
        form = MasjidForm()
    return render(request, "mosques/masjid_form.html", {"form": form})


def detail_masjid(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    is_member = request.user.is_authenticated and (
        request.user.is_platform_admin
        or masjid.anggota.filter(user=request.user, status="aktif").exclude(peran=Role.JAMAAH).exists()
    )
    return render(
        request,
        "mosques/detail_masjid.html",
        {
            "masjid": masjid,
            "galeri": masjid.galeri.all(),
            "units": masjid.units.all(),
            "is_member": is_member,
            "can_edit_masjid": request.user.is_authenticated
            and permission_level(request.user, "mosque.edit_profile", masjid) == "full",
        },
    )


@login_required
def edit_masjid(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    _require_edit(request, masjid)
    if request.method == "POST":
        form = MasjidForm(request.POST, request.FILES, instance=masjid)
        if form.is_valid():
            form.save()
            messages.success(request, "Profil masjid diperbarui.")
            return redirect("mosques:detail", slug=masjid.slug)
    else:
        form = MasjidForm(instance=masjid)
    return render(request, "mosques/masjid_form.html", {"form": form, "masjid": masjid})


@login_required
def gallery_manage(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    _require_edit(request, masjid)
    galeri = masjid.galeri.all()
    if request.method == "POST":
        form = GalleryForm(request.POST, request.FILES)
        if form.is_valid():
            g = form.save(commit=False)
            g.masjid = masjid
            g.save()
            messages.success(request, "Foto galeri ditambahkan.")
            return redirect("mosques:detail", slug=masjid.slug)
    else:
        form = GalleryForm()
    return render(request, "mosques/gallery_form.html", {"masjid": masjid, "form": form, "galeri": galeri})


@login_required
def members(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    _require_member(request, masjid)
    can_manage = permission_level(request.user, "mosque.manage_members", masjid) == "full"

    if request.method == "POST":
        if not can_manage:
            raise PermissionDenied("Anda tidak punya izin mengelola pengurus.")
        action = request.POST.get("action")

        if action == "change_role":
            membership = get_object_or_404(Membership, pk=request.POST.get("membership_id"), masjid=masjid)
            peran = request.POST.get("peran")
            if membership.user == request.user:
                messages.error(request, "Anda tidak dapat mengubah peran akun sendiri.")
            elif peran in dict(Role.choices) and peran != Role.JAMAAH:
                membership.peran = peran
                membership.save(update_fields=["peran", "tanggal_diubah"])
                messages.success(request, f"Peran {membership.user.nama} diubah menjadi {membership.get_peran_display()}.")
            return redirect("mosques:members", slug=masjid.slug)

        if action == "remove":
            membership = get_object_or_404(Membership, pk=request.POST.get("membership_id"), masjid=masjid)
            if membership.user == request.user:
                messages.error(request, "Anda tidak dapat menghapus keanggotaan sendiri.")
            else:
                nama = membership.user.nama
                membership.delete()
                messages.success(request, f"{nama} dihapus dari pengurus.")
            return redirect("mosques:members", slug=masjid.slug)

    from accounts.forms import role_choices_grouped
    return render(request, "mosques/members.html", {
        "masjid": masjid,
        "anggota": masjid.anggota.select_related("user").all(),
        "can_manage": can_manage,
        "role_groups": role_choices_grouped(),
    })


@login_required
def units(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    _require_member(request, masjid)
    return render(request, "mosques/units.html", {"masjid": masjid, "units": masjid.units.all()})


@login_required
def announcements(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    level = permission_level(request.user, "mosque.announcements", masjid)
    if level is None:
        raise PermissionDenied("Anda tidak memiliki akses ke fitur ini.")
    qs = masjid.pengumuman.all()
    if level == "read":
        qs = qs.filter(status="terbit")
    return render(request, "mosques/announcements.html", {"masjid": masjid, "pengumuman": qs})


@login_required
def announcements_add(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    _require_member(request, masjid)
    if permission_level(request.user, "mosque.announcements", masjid) != "full":
        raise PermissionDenied("Anda tidak punya izin untuk membuat pengumuman.")
    if request.method == "POST":
        form = AnnouncementForm(request.POST)
        if form.is_valid():
            a = form.save(commit=False)
            a.masjid = masjid
            a.created_by = request.user
            if a.status == "terbit":
                a.published_at = timezone.now()
            a.save()
            messages.success(request, "Pengumuman dibuat.")
            return redirect("mosques:announcements", slug=masjid.slug)
    else:
        form = AnnouncementForm()
    return render(request, "mosques/announcement_form.html", {"masjid": masjid, "form": form})


@login_required
def archive(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    _require_member(request, masjid)
    return render(request, "mosques/archive.html", {"masjid": masjid, "dokumen": masjid.arsip_dokumen.all()})


@login_required
def archive_add(request, slug):
    masjid = get_object_or_404(Masjid, slug=slug)
    _require_member(request, masjid)
    if permission_level(request.user, "mosque.documents", masjid) != "full":
        raise PermissionDenied("Anda tidak punya izin untuk mengelola arsip dokumen.")
    if request.method == "POST":
        form = DocumentArchiveForm(request.POST, request.FILES)
        if form.is_valid():
            d = form.save(commit=False)
            d.masjid = masjid
            d.uploaded_by = request.user
            d.save()
            messages.success(request, "Dokumen diunggah.")
            return redirect("mosques:archive", slug=masjid.slug)
    else:
        form = DocumentArchiveForm()
    return render(request, "mosques/archive_form.html", {"masjid": masjid, "form": form})


# --- Portal jamaah publik (read-only, tanpa login) ---

def _active_masjid_or_404(slug):
    return get_object_or_404(Masjid, slug=slug, status="aktif")


def public_index(request):
    masjids = Masjid.objects.filter(status="aktif").order_by("nama")
    return render(request, "public/index.html", {"masjids": masjids})


def public_profile(request, slug):
    masjid = _active_masjid_or_404(slug)
    return render(request, "public/profile.html", {
        "masjid": masjid,
        "galeri": masjid.galeri.all(),
        "pengurus": masjid.anggota.filter(status="aktif").select_related("user"),
        "pengumuman": masjid.pengumuman.filter(status="terbit", target="public")[:10],
    })


def public_jadwal(request, slug):
    from django.utils import timezone
    from worship.models import PrayerTime
    from worship.services import refresh_jadwal_harian, status_sholat_saat_ini

    masjid = _active_masjid_or_404(slug)
    today = timezone.now().date()
    jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=today).first()
    if not jadwal:
        refresh_jadwal_harian(masjid, today)
        jadwal = PrayerTime.objects.filter(masjid=masjid, tanggal=today).first()
    status = status_sholat_saat_ini(masjid, today) if jadwal else None
    jadwals = PrayerTime.objects.filter(masjid=masjid).order_by("-tanggal")[:7]
    return render(request, "public/jadwal.html", {
        "masjid": masjid, "jadwal": jadwal, "status": status, "jadwals": jadwals,
    })


def public_khutbah(request, slug):
    from worship.models import Khutbah

    masjid = _active_masjid_or_404(slug)
    kategori = request.GET.get("kategori", "")
    qs = Khutbah.objects.filter(masjid=masjid, status="terbit").order_by("-tanggal")
    counts = {k: qs.filter(kategori=k).count() for k, _ in Khutbah.KATEGORI_CHOICES}
    if kategori in counts:
        qs = qs.filter(kategori=kategori)
    else:
        kategori = ""
    return render(request, "public/khutbah_list.html", {
        "masjid": masjid, "khutbah": qs, "kategori": kategori, "counts": counts,
        "total_terbit": Khutbah.objects.filter(masjid=masjid, status="terbit").count(),
    })


def public_khutbah_detail(request, slug, pk):
    from worship.models import Khutbah

    masjid = _active_masjid_or_404(slug)
    khutbah = get_object_or_404(Khutbah, pk=pk, masjid=masjid, status="terbit")
    return render(request, "public/khutbah_detail.html", {
        "masjid": masjid, "khutbah": khutbah, "blocks": khutbah.blocks,
        "sections": [b["text"] for b in khutbah.blocks if b["t"] == "h"],
    })


def public_kajian(request, slug):
    from worship.models import KajianEvent

    masjid = _active_masjid_or_404(slug)
    kategori = request.GET.get("kategori", "")
    qs = KajianEvent.objects.filter(masjid=masjid, status="terbit").order_by("-mulai")
    counts = {k: qs.filter(kategori=k).count() for k, _ in KajianEvent.KATEGORI_CHOICES}
    if kategori in counts:
        qs = qs.filter(kategori=kategori)
    else:
        kategori = ""
    return render(request, "public/kajian_list.html", {
        "masjid": masjid, "kajian": qs, "kategori": kategori, "counts": counts,
        "total_terbit": KajianEvent.objects.filter(masjid=masjid, status="terbit").count(),
    })


def public_kajian_detail(request, slug, pk):
    from worship.models import KajianEvent

    masjid = _active_masjid_or_404(slug)
    kajian = get_object_or_404(KajianEvent, pk=pk, masjid=masjid, status="terbit")
    blocks = kajian.blocks
    return render(request, "public/kajian_detail.html", {
        "masjid": masjid, "kajian": kajian, "blocks": blocks,
        "sections": [b["text"] for b in blocks if b["t"] == "h"],
    })
