/**
 * ArenaX — Tournament Banner 16:9 Interactive Cropper (Update 7.0)
 * Allows panning, zooming, repositioning, and cropping to a fixed 16:9 aspect ratio.
 */

let cropperState = {
  img: null,
  scale: 1,
  minScale: 0.1,
  maxScale: 4,
  offsetX: 0,
  offsetY: 0,
  isDragging: false,
  startX: 0,
  startY: 0,
  cropW: 640,
  cropH: 360,
  targetRatio: 16 / 9
};

function initBannerCropper(fileInputId, modalId, canvasId, sliderId, applyBtnId, previewImgId, previewContainerId, hiddenDataId) {
  const fileInput = document.getElementById(fileInputId);
  const modalEl = document.getElementById(modalId);
  const canvas = document.getElementById(canvasId);
  const slider = document.getElementById(sliderId);
  const applyBtn = document.getElementById(applyBtnId);
  const previewImg = document.getElementById(previewImgId);
  const previewContainer = document.getElementById(previewContainerId);
  const hiddenData = document.getElementById(hiddenDataId);

  if (!fileInput || !modalEl || !canvas) return;

  const modal = new bootstrap.Modal(modalEl);
  const ctx = canvas.getContext('2d');

  fileInput.addEventListener('change', function(e) {
    const file = e.target.files[0];
    if (!file) return;

    if (!file.type.match(/^image\//)) {
      alert('Please select a valid image file (PNG, JPG, JPEG, WEBP).');
      fileInput.value = '';
      return;
    }

    const reader = new FileReader();
    reader.onload = function(evt) {
      const img = new Image();
      img.onload = function() {
        cropperState.img = img;
        setupCanvas();
        modal.show();
      };
      img.src = evt.target.result;
    };
    reader.readAsDataURL(file);
  });

  function setupCanvas() {
    const containerW = modalEl.querySelector('.modal-body').clientWidth || 700;
    const viewW = Math.min(containerW - 30, 680);
    const viewH = Math.round(viewW / cropperState.targetRatio);

    canvas.width = viewW;
    canvas.height = viewH;
    cropperState.cropW = viewW;
    cropperState.cropH = viewH;

    // Calculate initial scale to cover the 16:9 crop box
    const scaleX = viewW / cropperState.img.width;
    const scaleY = viewH / cropperState.img.height;
    cropperState.scale = Math.max(scaleX, scaleY);
    cropperState.minScale = cropperState.scale * 0.75;
    cropperState.maxScale = cropperState.scale * 4;

    // Center image
    cropperState.offsetX = (viewW - cropperState.img.width * cropperState.scale) / 2;
    cropperState.offsetY = (viewH - cropperState.img.height * cropperState.scale) / 2;

    if (slider) {
      slider.min = cropperState.minScale;
      slider.max = cropperState.maxScale;
      slider.step = (cropperState.maxScale - cropperState.minScale) / 100;
      slider.value = cropperState.scale;
    }

    draw();
  }

  function draw() {
    if (!cropperState.img) return;
    ctx.clearRect(0, 0, canvas.width, canvas.height);

    ctx.save();
    ctx.drawImage(
      cropperState.img,
      cropperState.offsetX,
      cropperState.offsetY,
      cropperState.img.width * cropperState.scale,
      cropperState.img.height * cropperState.scale
    );
    ctx.restore();

    // Subtle 16:9 frame guide
    ctx.strokeStyle = '#00f0ff';
    ctx.lineWidth = 2;
    ctx.strokeRect(1, 1, canvas.width - 2, canvas.height - 2);

    // Rule of thirds grid lines
    ctx.strokeStyle = 'rgba(0, 240, 255, 0.25)';
    ctx.lineWidth = 1;
    ctx.beginPath();
    ctx.moveTo(canvas.width / 3, 0);
    ctx.lineTo(canvas.width / 3, canvas.height);
    ctx.moveTo((canvas.width / 3) * 2, 0);
    ctx.lineTo((canvas.width / 3) * 2, canvas.height);
    ctx.moveTo(0, canvas.height / 3);
    ctx.lineTo(canvas.width, canvas.height / 3);
    ctx.moveTo(0, (canvas.height / 3) * 2);
    ctx.lineTo(canvas.width, (canvas.height / 3) * 2);
    ctx.stroke();
  }

  // Mouse & Touch Pan Handling
  canvas.addEventListener('mousedown', function(e) {
    cropperState.isDragging = true;
    cropperState.startX = e.clientX - cropperState.offsetX;
    cropperState.startY = e.clientY - cropperState.offsetY;
    canvas.style.cursor = 'grabbing';
  });

  window.addEventListener('mousemove', function(e) {
    if (!cropperState.isDragging) return;
    cropperState.offsetX = e.clientX - cropperState.startX;
    cropperState.offsetY = e.clientY - cropperState.startY;
    draw();
  });

  window.addEventListener('mouseup', function() {
    cropperState.isDragging = false;
    if (canvas) canvas.style.cursor = 'grab';
  });

  // Touch support for tablets/mobile
  canvas.addEventListener('touchstart', function(e) {
    if (e.touches.length === 1) {
      cropperState.isDragging = true;
      cropperState.startX = e.touches[0].clientX - cropperState.offsetX;
      cropperState.startY = e.touches[0].clientY - cropperState.offsetY;
    }
  }, { passive: true });

  canvas.addEventListener('touchmove', function(e) {
    if (!cropperState.isDragging || e.touches.length !== 1) return;
    cropperState.offsetX = e.touches[0].clientX - cropperState.startX;
    cropperState.offsetY = e.touches[0].clientY - cropperState.startY;
    draw();
  }, { passive: true });

  canvas.addEventListener('touchend', function() {
    cropperState.isDragging = false;
  });

  // Zoom Slider
  if (slider) {
    slider.addEventListener('input', function(e) {
      const newScale = parseFloat(e.target.value);
      const cx = canvas.width / 2;
      const cy = canvas.height / 2;
      const ratio = newScale / cropperState.scale;

      cropperState.offsetX = cx - (cx - cropperState.offsetX) * ratio;
      cropperState.offsetY = cy - (cy - cropperState.offsetY) * ratio;
      cropperState.scale = newScale;
      draw();
    });
  }

  // Mouse wheel zoom
  canvas.addEventListener('wheel', function(e) {
    e.preventDefault();
    const zoomFactor = e.deltaY < 0 ? 1.05 : 0.95;
    let newScale = cropperState.scale * zoomFactor;
    newScale = Math.max(cropperState.minScale, Math.min(cropperState.maxScale, newScale));

    const rect = canvas.getBoundingClientRect();
    const mx = e.clientX - rect.left;
    const my = e.clientY - rect.top;
    const ratio = newScale / cropperState.scale;

    cropperState.offsetX = mx - (mx - cropperState.offsetX) * ratio;
    cropperState.offsetY = my - (my - cropperState.offsetY) * ratio;
    cropperState.scale = newScale;

    if (slider) slider.value = newScale;
    draw();
  }, { passive: false });

  // Apply Crop
  if (applyBtn) {
    applyBtn.addEventListener('click', function() {
      if (!cropperState.img) return;

      // Render high-res 1280x720 canvas
      const targetW = 1280;
      const targetH = 720;
      const outCanvas = document.createElement('canvas');
      outCanvas.width = targetW;
      outCanvas.height = targetH;
      const outCtx = outCanvas.getContext('2d');

      const scaleMultiplier = targetW / canvas.width;
      outCtx.drawImage(
        cropperState.img,
        cropperState.offsetX * scaleMultiplier,
        cropperState.offsetY * scaleMultiplier,
        cropperState.img.width * cropperState.scale * scaleMultiplier,
        cropperState.img.height * cropperState.scale * scaleMultiplier
      );

      const croppedBase64 = outCanvas.toDataURL('image/jpeg', 0.9);
      if (hiddenData) hiddenData.value = croppedBase64;
      if (previewImg) previewImg.src = croppedBase64;
      if (previewContainer) previewContainer.style.display = 'block';

      modal.hide();
    });
  }
}

function removeBanner(fileInputId, hiddenDataId, previewContainerId, previewImgId) {
  const fileInput = document.getElementById(fileInputId);
  const hiddenData = document.getElementById(hiddenDataId);
  const previewContainer = document.getElementById(previewContainerId);
  const previewImg = document.getElementById(previewImgId);

  if (fileInput) fileInput.value = '';
  if (hiddenData) hiddenData.value = '';
  if (previewImg) previewImg.src = '';
  if (previewContainer) previewContainer.style.display = 'none';
}
