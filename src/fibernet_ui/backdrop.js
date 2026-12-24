// Vẽ ranh giới tỉnh, tên hai quần đảo và tên các điểm lên bản đồ Leaflet.
//
// Tên điểm tự chọn chỗ mỗi khi đổi mức thu phóng, sao cho chữ không đè lên nhau, không đè lên điểm khác
// và không dễ đọc nhầm thành tên của điểm khác. Phải đặt xa thì có nét mảnh nối về điểm. Chỗ nào chật quá
// thì ẩn bớt tên: phóng to là hiện ra, rê chuột vào điểm cũng thấy tên.
function drawBackdrop(map, provinces, islands, names) {
  const NEAR = 9, FAR = [20, 28], MARKER = 6, HIDDEN = 700;

  L.geoJSON(provinces, {
    interactive: false,
    style: {color: '#9aa3ad', weight: 0.8, fillColor: '#edf0f3', fillOpacity: 1},
  }).addTo(map);
  map.attributionControl.setPrefix('Ranh giới tỉnh: Free-GIS-Data (Nguyễn Duy Liêm)');
  L.control.zoom({position: 'topright', zoomInTitle: 'Phóng to', zoomOutTitle: 'Thu nhỏ'}).addTo(map);
  // Trên điện thoại, vuốt một ngón phải cuộn được trang; hai ngón để dời và phóng bản đồ.
  if (L.Browser.mobile) map.dragging.disable();

  function write([text, lat, lon], className) {
    const icon = L.divIcon({className, iconSize: [0, 0], html: '<span></span>'});
    const marker = L.marker([lat, lon], {icon, interactive: false, keyboard: false, zIndexOffset: 5000});
    const span = marker.addTo(map).getElement().firstChild;
    span.textContent = text;
    return {span, place: L.latLng(lat, lon), w: span.offsetWidth, h: span.offsetHeight};
  }

  const seas = islands.map(island => write(island, 'name sea'));
  const labels = names.map(name => ({
    ...write(name, 'name'),
    leader: L.polyline([], {color: '#191919', weight: 1, interactive: false}).addTo(map),
  }));

  // Các chỗ có thể đặt một nhãn cỡ w × h, tính từ điểm của nó: [dx, dy, giá]. Chỗ dễ đọc thì giá thấp.
  function places({w, h}) {
    const found = [];
    for (const shift of [0, -3.5, 3.5, -7, 7, -10.5, 10.5, -14, 14]) {
      const price = Math.abs(shift) / 2;
      found.push([NEAR, shift - h / 2, price], [-NEAR - w, shift - h / 2, price + 1]);
    }
    for (const shift of [0, -w / 8, w / 8, -w / 4, w / 4]) {
      const price = 4 + Math.abs(shift) / 2;
      found.push([shift - w / 2, 2 - NEAR - h, price], [shift - w / 2, NEAR - 2, price + 1]);
    }
    const lean = side => Math.min(1, Math.max(0, 0.5 - side));
    for (const gap of FAR) {
      for (let angle = 0; angle < 2 * Math.PI - 0.01; angle += Math.PI / 12) {
        const x = Math.cos(angle), y = Math.sin(angle);
        found.push([gap * x - w * lean(x), gap * y - h * lean(y), 5 * gap]);
      }
    }
    return found;
  }

  const nearest = ([x, y, w, h], at) => ({x: Math.min(Math.max(at.x, x), x + w), y: Math.min(Math.max(at.y, y), y + h)});
  const distance = (a, b) => Math.hypot(a.x - b.x, a.y - b.y);
  // Mắt gán tên cho điểm ngang hàng với chữ trước, nên lệch theo chiều dọc bị coi là xa hơn.
  function looks(box, at) {
    const end = nearest(box, at);
    return Math.hypot(end.x - at.x, 1.8 * (end.y - at.y));
  }
  const overlap = (a, b) =>
    Math.max(0, Math.min(a[0] + a[2], b[0] + b[2]) - Math.max(a[0], b[0])) *
    Math.max(0, Math.min(a[1] + a[3], b[1] + b[3]) - Math.max(a[1], b[1]));

  // Một chỗ đặt nhãn l trên màn hình, kèm điểm phạt không phụ thuộc chỗ của các nhãn khác.
  function spot(l, [dx, dy, price], frame) {
    const box = [l.at.x + dx, l.at.y + dy, l.w, l.h], end = nearest(box, l.at), far = distance(end, l.at) > FAR[0] - 3;
    const line = far ? [0.35, 0.6, 0.85].map(t => ({x: l.at.x + t * (end.x - l.at.x), y: l.at.y + t * (end.y - l.at.y)})) : [];
    const mine = far ? NEAR : looks(box, l.at);
    let cost = price + 15 * (l.w * l.h - overlap(box, frame));
    for (const sea of seas) cost += 15 * overlap(box, sea.box);
    for (const {at} of l.neighbours) {
      cost += 5 * overlap(box, [at.x - MARKER, at.y - MARKER, 2 * MARKER, 2 * MARKER]);
      cost += 20 * Math.max(0, mine + 4 - looks(box, at));
      cost += 80 * line.filter(p => distance(p, at) < MARKER + 2).length;
    }
    return {box, wide: [box[0] - 3, box[1], box[2] + 6, box[3]], from: l.at, end, line, cost};
  }

  const covered = (line, [x, y, w, h]) => line.filter(p => p.x > x && p.x < x + w && p.y > y && p.y < y + h).length;
  const side = (a, p) => Math.sign((a.end.x - a.from.x) * (p.y - a.from.y) - (a.end.y - a.from.y) * (p.x - a.from.x));
  const cross = (a, b) => side(a, b.from) !== side(a, b.end) && side(b, a.from) !== side(b, a.end);

  // Điểm phạt giữa hai nhãn: chữ đè hoặc dính vào nhau, nét nối đè lên chữ, hai nét nối cắt nhau.
  function clash(a, b) {
    let sum = 15 * overlap(a.wide, b.box);
    if (a.line.length) sum += 80 * covered(a.line, b.box);
    if (b.line.length) sum += 80 * covered(b.line, a.box);
    if (a.line.length && b.line.length && cross(a, b)) sum += 80;
    return sum;
  }

  function arrange() {
    const size = map.getSize(), frame = [0, 0, size.x, size.y];
    for (const l of [...seas, ...labels]) l.at = map.latLngToContainerPoint(l.place);
    for (const sea of seas) sea.box = [sea.at.x - sea.w / 2, sea.at.y - sea.h / 2, sea.w, sea.h];
    for (const l of labels) {
      l.neighbours = labels.filter(other => other !== l
        && Math.abs(other.at.x - l.at.x) < l.w + other.w + 60 && Math.abs(other.at.y - l.at.y) < 90);
      l.spots = places(l).map(place => spot(l, place, frame));
      // Điểm đầu danh sách là trung tâm mặc định, nên tên nó được giữ lại lâu hơn.
      l.spots.push(l.spot = {box: [0, 0, 0, 0], wide: [0, 0, 0, 0], line: [], cost: l === labels[0] ? 2 * HIDDEN : HIDDEN});
    }
    const cost = (l, at) => l.neighbours.reduce((sum, other) => sum + clash(at, other.spot), at.cost);

    // Thử chỗ ngẫu nhiên rồi nguội dần để không mắc kẹt, làm vài lượt và giữ lượt tốt nhất.
    // Hạt giống cố định nên lần nào cũng ra một kết quả; tệp càng nhiều điểm thì càng ít lượt, để không treo trang.
    let seed = 1, best = {total: Infinity};
    const random = () => (seed = seed * 16807 % 2147483647) / 2147483647;
    for (let attempt = 0; attempt < 400 / labels.length; attempt++) {
      for (let heat = 300; heat > 1; heat *= 0.992) {
        for (const l of labels) {
          const next = l.spots[Math.floor(random() * l.spots.length)], change = cost(l, next) - cost(l, l.spot);
          if (change <= 0 || random() < Math.exp(-change / heat)) l.spot = next;
        }
      }
      for (let round = 0; round < 5; round++) {
        for (const l of labels) {
          const costs = l.spots.map(at => cost(l, at));
          l.spot = l.spots[costs.indexOf(Math.min(...costs))];
        }
      }
      const total = labels.reduce((sum, l) => sum + cost(l, l.spot), 0);
      if (total < best.total) best = {total, spots: labels.map(l => l.spot)};
    }

    labels.forEach((l, i) => {
      const {box, end, line} = best.spots[i];
      l.span.style.transform = `translate(${box[0] - l.at.x}px, ${box[1] - l.at.y}px)`;
      l.span.style.visibility = box[2] ? 'visible' : 'hidden';
      l.leader.setLatLngs(line.length ? [l.place, map.containerPointToLatLng([end.x, end.y])] : []);
    });
  }

  // Cho trình đọc màn hình: khung bản đồ là một trang riêng nên phải tự khai báo tiếng Việt và có tên;
  // phím Tab dừng ở từng tuyến mà Leaflet không đặt tên cho tuyến.
  document.documentElement.lang = 'vi';
  if (window.frameElement) window.frameElement.title = 'Bản đồ mạng cáp';
  map.on('layeradd', ({layer}) => {
    const tooltip = layer instanceof L.Path && layer.getTooltip();
    if (!tooltip) return;
    const label = new DOMParser().parseFromString(tooltip.getContent(), 'text/html').body.textContent.trim();
    layer.getElement().setAttribute('role', 'img');
    layer.getElement().setAttribute('aria-label', label);
  });

  map.on('zoomend', arrange);
  arrange();
}
