from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from accounts.decorators import permission_required, tenant_required
from accounts.permissions import permission_level
from mosques.models import Masjid

from .forms import DoaItemForm, QurbanParticipantForm, WakafCertificateForm
from .models import DoaItem, QurbanParticipant, WakafCertificate
from .services import qibla_direction


def index(request):
    return redirect("mosques_public:index")


def _public_masjid(slug):
    return get_object_or_404(Masjid, slug=slug, status="aktif")


# ---------- Portal publik (Fase 2, read-only / publik) ----------

def public_wakaf(request, slug):
    masjid = _public_masjid(slug)
    wakaf = WakafCertificate.objects.filter(masjid=masjid, status="aktif")
    total = wakaf.aggregate(s=Sum("nominal"))["s"] or 0
    return render(request, "portal/wakaf.html", {"masjid": masjid, "sertifikat": wakaf, "total": total})


def public_qurban(request, slug):
    masjid = _public_masjid(slug)
    if request.method == "POST":
        form = QurbanParticipantForm(request.POST)
        if form.is_valid():
            q = form.save(commit=False)
            q.masjid = masjid
            q.save()
            messages.success(request, "Pendaftaran qurban berhasil dikirim.")
            return redirect("portal:public_qurban", slug=slug)
    else:
        form = QurbanParticipantForm()
    peserta = QurbanParticipant.objects.filter(masjid=masjid).exclude(status="batal")
    return render(request, "portal/qurban.html", {"masjid": masjid, "form": form, "peserta": peserta})


def public_doa(request, slug):
    masjid = _public_masjid(slug)
    kategori = request.GET.get("kategori", "")
    qs = DoaItem.objects.filter(is_active=True).filter(masjid__isnull=True)
    qs = qs | DoaItem.objects.filter(is_active=True, masjid=masjid)
    if kategori:
        qs = qs.filter(kategori=kategori)
    items = qs.distinct()
    return render(request, "portal/doa.html", {"masjid": masjid, "items": items, "kategori": kategori})


def public_kiblat(request, slug):
    masjid = _public_masjid(slug)
    bearing = None
    if masjid.lat is not None and masjid.lng is not None:
        bearing = round(qibla_direction(masjid.lat, masjid.lng), 1)
    return render(request, "portal/kiblat.html", {"masjid": masjid, "bearing": bearing})


def public_zakat(request, slug):
    masjid = _public_masjid(slug)
    hasil = None
    if request.method == "POST":
        try:
            harta = float(request.POST.get("harta", "0").replace(".", "").replace(",", ""))
            nisab = float(request.POST.get("nisab", "85000000").replace(".", "").replace(",", ""))
            if harta >= nisab:
                hasil = {"harta": harta, "nisab": nisab, "zakat": harta * 0.025, "wajib": True}
            else:
                hasil = {"harta": harta, "nisab": nisab, "zakat": 0, "wajib": False}
        except ValueError:
            messages.error(request, "Masukkan angka yang valid.")
    return render(request, "portal/zakat.html", {"masjid": masjid, "hasil": hasil})


def public_infaq(request, slug):
    masjid = _public_masjid(slug)
    return render(request, "portal/infaq.html", {"masjid": masjid})


def public_tasbih(request, slug):
    masjid = _public_masjid(slug)
    return render(request, "portal/tasbih.html", {"masjid": masjid})


def public_sertifikat_verify(request, kode):
    cert = WakafCertificate.objects.filter(kode_verifikasi=kode).select_related("masjid").first()
    return render(request, "portal/sertifikat_verify.html", {"sertifikat": cert, "kode": kode})


def public_doa_repeat(request, slug):
    masjid = _public_masjid(slug)
    items = DoaItem.objects.filter(is_active=True).filter(masjid__isnull=True)[:50]
    return render(request, "portal/doa.html", {"masjid": masjid, "items": items, "kategori": ""})


# ---------- Manajemen pengurus (Fase 2) ----------

def _require_masjid(request, slug=None):
    if not request.user.is_authenticated:
        raise PermissionDenied("Silakan login.")
    if slug:
        masjid = get_object_or_404(Masjid, slug=slug)
    else:
        masjid = getattr(request, "masjid", None)
        if not masjid:
            raise PermissionDenied("Pilih masjid terlebih dahulu.")
    return masjid


@tenant_required
@permission_required("mosque.qurban")
def manage_qurban(request):
    masjid = request.masjid
    peserta = QurbanParticipant.objects.filter(masjid=masjid)
    return render(request, "portal/manage_qurban.html", {"masjid": masjid, "peserta": peserta})


@tenant_required
@permission_required("mosque.qurban")
def manage_qurban_status(request, pk):
    masjid = request.masjid
    q = get_object_or_404(QurbanParticipant, pk=pk, masjid=masjid)
    if request.method == "POST":
        status = request.POST.get("status")
        if status in ("terdaftar", "dikonfirmasi", "batal"):
            q.status = status
            q.save(update_fields=["status"])
            messages.success(request, "Status peserta qurban diperbarui.")
    return redirect("portal:manage_qurban")


@tenant_required
@permission_required("mosque.certificates")
def manage_certificates(request):
    masjid = request.masjid
    certs = WakafCertificate.objects.filter(masjid=masjid)
    return render(request, "portal/manage_certificates.html", {"masjid": masjid, "sertifikat": certs})


@tenant_required
@permission_required("mosque.certificates")
def certificate_add(request):
    masjid = request.masjid
    if request.method == "POST":
        form = WakafCertificateForm(request.POST)
        if form.is_valid():
            cert = form.save(commit=False)
            cert.masjid = masjid
            cert.save()
            messages.success(request, "Sertifikat wakaf digital dibuat.")
            return redirect("portal:certificate_detail", pk=cert.pk)
    else:
        form = WakafCertificateForm()
    return render(request, "portal/certificate_form.html", {"masjid": masjid, "form": form})


@tenant_required
def certificate_detail(request, pk):
    masjid = request.masjid
    cert = get_object_or_404(WakafCertificate, pk=pk, masjid=masjid)
    return render(request, "portal/certificate_detail.html", {"masjid": masjid, "cert": cert})


@tenant_required
@permission_required("portal.manage")
def manage_doa(request):
    masjid = request.masjid
    items = DoaItem.objects.filter(masjid=masjid)
    return render(request, "portal/manage_doa.html", {"masjid": masjid, "items": items})


@tenant_required
@permission_required("portal.manage")
def doa_add(request):
    masjid = request.masjid
    if request.method == "POST":
        form = DoaItemForm(request.POST)
        if form.is_valid():
            item = form.save(commit=False)
            item.masjid = masjid
            item.save()
            messages.success(request, "Doa/dzikir ditambahkan.")
            return redirect("portal:manage_doa")
    else:
        form = DoaItemForm()
    return render(request, "portal/doa_form.html", {"masjid": masjid, "form": form})
