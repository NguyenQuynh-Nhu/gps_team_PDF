/* Trang chủ: chọn loại tài liệu, kéo thả file, xem trước dữ liệu.
   Phần xem trước gọi /preview — máy chủ đọc file bằng chính data_loader.py
   và validators.py, nên kết quả xem trước khớp với lúc tạo PDF thật. */
(function () {
  var form = document.getElementById('genForm');
  if (!form) return;
  var $ = function (id) { return document.getElementById(id); };
  var input = $('data_file'), drop = $('drop');
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };

  function type() { return form.querySelector('input[name="doc_type"]:checked'); }

  function showNeed() {
    var t = type();
    $('curType').textContent = t.dataset.label;
    $('tryBtn').setAttribute('formaction', t.dataset.try);
  }

  function setGo(enabled, text, hint) {
    $('goBtn').disabled = !enabled;
    $('goText').textContent = text;
    $('goHint').innerHTML = hint;
  }

  function renderPreview(d) {
    var box = $('preview'), bar = $('previewBar'), tbl = $('previewTable');
    box.hidden = false;
    if (!d.ok) {
      bar.innerHTML = '<div class="note note--err"><b>Không đọc được file.</b> ' + esc(d.error) + '</div>';
      tbl.innerHTML = '';
      setGo(false, 'Bắt đầu', 'Hãy chọn lại file khác.');
      return;
    }
    var bad = d.total - d.valid;
    if (d.missing.length) {
      bar.innerHTML = '<div class="note note--err"><b>File chưa khớp với loại “' + esc(type().dataset.label) +
        '”.</b> Thiếu cột: ' + d.missing.map(function (m) { return '<code>' + esc(m.key) + '</code> (' + esc(m.label) + ')'; }).join(', ') +
        '. Có thể bạn chọn nhầm loại tài liệu, hoặc hãy tải file mẫu để xem đúng tên cột. Bên dưới là các cột đang có trong file của bạn.</div>';
      setGo(false, 'Bắt đầu', 'Cần sửa tên cột trong file trước khi tạo.');
    } else {
      bar.innerHTML =
        '<div class="sum"><span class="sum__item"><b>' + d.total + '</b> dòng dữ liệu</span>' +
        '<span class="sum__item sum__item--ok"><b>' + d.valid + '</b> dòng sẵn sàng tạo PDF</span>' +
        (bad ? '<span class="sum__item sum__item--warn"><b>' + bad + '</b> dòng có lỗi, sẽ bỏ qua và ghi vào log</span>' : '') +
        '</div>';
      setGo(d.valid > 0, 'Bắt đầu tạo ' + d.valid + ' PDF',
        d.valid > 0 ? (bad ? 'Dòng lỗi sẽ được bỏ qua và liệt kê ở trang kết quả.' : 'Dữ liệu ổn, bấm để tạo.')
                    : 'Không có dòng nào hợp lệ để tạo PDF.');
    }
    var h = '<table><thead><tr><th></th><th>Dòng</th>' + d.columns.map(function (c) {
      return '<th>' + esc(c.label.replace(' (VNĐ)', '')) + '<small>' + esc(c.key) + '</small></th>';
    }).join('') + '</tr></thead><tbody>';
    d.rows.forEach(function (r) {
      var err = r.errors.length > 0;
      h += '<tr class="' + (err ? 'is-bad' : '') + '"><td class="st">' + (d.missing.length ? '' : (err ? '<i class="dot dot--bad" title="Có lỗi"></i>' : '<i class="dot dot--ok" title="Hợp lệ"></i>')) +
        '</td><td class="ln">' + r.line + '</td>' + r.cells.map(function (v) {
          return '<td class="' + (v === '' ? 'blank' : '') + '">' + (v === '' ? 'trống' : esc(v)) + '</td>';
        }).join('') + '</tr>';
      if (err) h += '<tr class="errrow"><td></td><td colspan="' + (d.columns.length + 1) + '">' + r.errors.map(esc).join(' · ') + '</td></tr>';
    });
    h += '</tbody></table>';
    if (d.total > d.rows.length) h += '<p class="more">… và ' + (d.total - d.rows.length) + ' dòng nữa</p>';
    tbl.innerHTML = h;
  }

  function loadPreview() {
    var f = input.files[0];
    if (!f) return;
    $('preview').hidden = false;
    $('previewBar').innerHTML = '<div class="note">Đang đọc file…</div>';
    $('previewTable').innerHTML = '';
    var fd = new FormData();
    fd.append('doc_type', type().value);
    fd.append('data_file', f);
    fetch(form.dataset.previewUrl, { method: 'POST', body: fd })
      .then(function (r) { return r.json(); })
      .then(renderPreview)
      .catch(function () {
        $('previewBar').innerHTML = '<div class="note">Không xem trước được, nhưng bạn vẫn có thể bấm tạo PDF.</div>';
        setGo(true, 'Bắt đầu', '');
      });
  }

  function onFile() {
    var f = input.files[0];
    if (!f) return;
    var kb = f.size < 1048576 ? (f.size / 1024).toFixed(1) + ' KB' : (f.size / 1048576).toFixed(1) + ' MB';
    drop.classList.add('has-file');
    $('dropMain').innerHTML = '<b>' + esc(f.name) + '</b> · ' + kb;
    loadPreview();
  }

  input.addEventListener('change', onFile);
  ['dragenter', 'dragover'].forEach(function (e) { drop.addEventListener(e, function () { drop.classList.add('is-drag'); }); });
  ['dragleave', 'drop'].forEach(function (e) { drop.addEventListener(e, function () { drop.classList.remove('is-drag'); }); });

  form.querySelectorAll('input[name="doc_type"]').forEach(function (r) {
    r.addEventListener('change', function () { showNeed(); if (input.files[0]) loadPreview(); });
  });

  form.addEventListener('submit', function (e) {
    var viaTry = e.submitter && e.submitter.getAttribute('formaction');
    if (!viaTry && !input.files[0]) { e.preventDefault(); return; }
    $('overlay').hidden = false;
  });
  window.addEventListener('pageshow', function () { $('overlay').hidden = true; });

  showNeed();
})();
