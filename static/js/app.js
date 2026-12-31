(function () {
  if ('serviceWorker' in navigator) {
    // Saat pengembangan di localhost, lepas service worker agar cache lama
    // tidak membuat halaman/menu terlihat "refused to connect".
    const isLocalDev = ['localhost', '127.0.0.1'].includes(location.hostname);
    window.addEventListener('load', () => {
      if (isLocalDev) {
        navigator.serviceWorker.getRegistrations()
          .then((regs) => regs.forEach((reg) => reg.unregister()))
          .catch(() => {});
      } else {
        navigator.serviceWorker.register('/sw.js').catch(() => {});
      }
    });
  }

  // Dengarkan perintah bunyi dari service worker (notifikasi waktu sholat).
  if ('serviceWorker' in navigator) {
    navigator.serviceWorker.addEventListener('message', (event) => {
      const d = event.data || {};
      if (d.type === 'play-sound') {
        playNotifSound(d.soundType || 'beep');
      }
    });
  }

  function playNotifSound(type) {
    try {
      const ctx = new (window.AudioContext || window.webkitAudioContext)();
      const tones = type === 'bell' ? [880] : type === 'chime' ? [523.25, 783.99] : [660];
      const dur = tones.length > 1 ? 0.5 : 1.1;
      let t0 = ctx.currentTime;
      tones.forEach(function (freq) {
        const o = ctx.createOscillator();
        const g = ctx.createGain();
        o.type = 'sine';
        o.frequency.value = freq;
        o.connect(g);
        g.connect(ctx.destination);
        g.gain.setValueAtTime(0.001, t0);
        g.gain.exponentialRampToValueAtTime(0.35, t0 + 0.02);
        g.gain.exponentialRampToValueAtTime(0.001, t0 + dur);
        o.start(t0);
        o.stop(t0 + dur + 0.05);
        t0 += dur + 0.08;
      });
    } catch (e) {}
  }

  function updateOnlineStatus() {
    const indicator = document.getElementById('offline-indicator');
    if (!indicator) return;
    if (navigator.onLine) {
      indicator.classList.add('hidden');
    } else {
      indicator.classList.remove('hidden');
    }
  }
  window.addEventListener('online', updateOnlineStatus);
  window.addEventListener('offline', updateOnlineStatus);

  // Bungkus tabel biasa agar bisa digeser horizontal di layar kecil.
  function makeTablesScrollable() {
    document.querySelectorAll('main table').forEach((table) => {
      if (table.classList.contains('responsive-table')) return;
      if (table.parentElement && table.parentElement.classList.contains('overflow-x-auto')) return;
      const wrap = document.createElement('div');
      wrap.className = 'overflow-x-auto -mx-1 px-1';
      table.parentNode.insertBefore(wrap, table);
      wrap.appendChild(table);
    });
  }

  // Tombol "Ambil GPS Lokasi" pada form koordinat masjid.
  function initGpsButtons() {
    document.querySelectorAll('[data-gps-btn]').forEach((btn) => {
      const form = btn.closest('form');
      const status = btn.parentElement.querySelector('[data-gps-status]');
      const lat = form && form.querySelector('[name="lat"]');
      const lng = form && form.querySelector('[name="lng"]');
      if (!lat || !lng) return;
      btn.addEventListener('click', () => {
        if (!navigator.geolocation) {
          if (status) status.textContent = 'Perangkat/browser ini tidak mendukung GPS.';
          return;
        }
        const original = btn.innerHTML;
        btn.disabled = true;
        btn.innerHTML = '<i class="fa-solid fa-spinner fa-spin"></i> Mengambil lokasi...';
        if (status) status.textContent = 'Meminta izin lokasi...';
        navigator.geolocation.getCurrentPosition((pos) => {
          lat.value = pos.coords.latitude.toFixed(8);
          lng.value = pos.coords.longitude.toFixed(8);
          document.dispatchEvent(new CustomEvent('masjid:location', {
            detail: { lat: pos.coords.latitude, lng: pos.coords.longitude, accuracy: pos.coords.accuracy },
          }));
          if (status) status.textContent = 'Lokasi diambil (akurasi \u00b1' + Math.round(pos.coords.accuracy) + ' m). Periksa di peta lalu simpan.';
          btn.disabled = false;
          btn.innerHTML = original;
        }, (err) => {
          const msg = { 1: 'Izin lokasi ditolak.', 2: 'Lokasi tidak tersedia.', 3: 'Waktu pengambilan lokasi habis.' }[err.code] || 'Gagal mengambil lokasi.';
          if (status) status.textContent = msg + (window.isSecureContext ? '' : ' GPS hanya berfungsi di HTTPS atau localhost.');
          btn.disabled = false;
          btn.innerHTML = original;
        }, { enableHighAccuracy: true, timeout: 15000, maximumAge: 0 });
      });
    });
  }

  // Kalender modern (Vanilla Calendar Pro) untuk input tanggal.
  function initDatePickers() {
    if (typeof VanillaCalendarPro === 'undefined') return;
    const Calendar = VanillaCalendarPro.Calendar;
    const timeExtension = VanillaCalendarPro.time;

    document.querySelectorAll('input[type="date"], input[type="datetime-local"]').forEach((input) => {
      if (input.dataset.vcReady || input.disabled || input.readOnly) return;
      input.dataset.vcReady = '1';

      const withTime = input.type === 'datetime-local';
      const initial = input.value || '';
      const initialDate = initial.slice(0, 10);
      const initialTime = withTime && initial.indexOf('T') > -1 ? initial.slice(11, 16) : '';

      // Vanilla Calendar Pro bekerja paling baik pada input teks;
      // nilai tetap memakai format ISO yang dipahami Django.
      input.type = 'text';
      input.autocomplete = 'off';
      input.placeholder = withTime ? 'Pilih tanggal & waktu' : 'Pilih tanggal';

      const options = {
        inputMode: true,
        selectedTheme: 'light',
        selectionDatesMode: 'single',
        selectedDate: initialDate ? [initialDate] : undefined,
        onChangeToInput(self) {
          const picked = self.context.selectedDates && self.context.selectedDates[0];
          if (!picked) return;
          input.value = withTime ? picked + 'T' + (self.context.selectedTime || '00:00') : picked;
        },
      };
      if (withTime) {
        options.extensions = [timeExtension];
        options.selectionTimeMode = 24;
        options.selectedTime = initialTime || '00:00';
      }
      new Calendar(input, options).init();
    });
  }

  document.addEventListener('DOMContentLoaded', () => {
    updateOnlineStatus();
    makeTablesScrollable();
    initGpsButtons();
    initDatePickers();
  });
})();
