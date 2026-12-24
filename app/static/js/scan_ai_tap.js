(function () {
  'use strict';

  // ===========================
  // Configuration and constants
  // ===========================
  const CONFIG = window.SAI_CONFIG || {};
  const TXT = CONFIG.txt || {};
  const IS_KM = CONFIG.isKm === true;

  const STORAGE_MODE_KEY = 'dg_active_mode';
  const STORAGE_RESULTS_KEY = 'sai_saved_results_v3';
  const GUIDE_SCAN_KEY = 'ricecare_seen_guide_scan_v1';
  const GUIDE_SYMPTOM_KEY = 'ricecare_seen_guide_symptom_v1';

  const MAX_CONF_RATIO = 0.90;
  const MAX_SAVED_SCANS = 5;
  const DIAGNOSE_TIMEOUT_MS = 60000;

  const SCAN_MESSAGES = IS_KM
    ? [
        'កំពុងស្កេនស្លឹកស្រូវ...',
        'កំពុងវិភាគរោគសញ្ញាក្នុង MySQL...',
        'កំពុងគណនាច្បាប់ និងវិធីព្យាបាល...'
      ]
    : [
        'Scanning leaf...',
        'Matching symptoms in MySQL...',
        'Computing rules and treatments...'
      ];

  // ===========================
  // Application state
  // ===========================
  let aiReady = false;
  let aiError = null;
  let analysisMode = 'balanced';
  let cameraStream = null;
  let cameraFacing = 'environment';
  let isPolling = false;
  let pollTimer = null;
  let pollDelay = 900;
  let clearToken = 0;
  let dragDepth = 0;
  let noticeTimer = null;
  let savedScans = [];

  const activeControllers = new Set();
  const temporaryBlobUrls = new Set();

  const $ = id => document.getElementById(id);
  const sleep = milliseconds =>
    new Promise(resolve => setTimeout(resolve, milliseconds));

  function escapeHtml(value) {
    return String(value ?? '').replace(/[&<>"']/g, character => ({
      '&': '&amp;',
      '<': '&lt;',
      '>': '&gt;',
      '"': '&quot;',
      "'": '&#39;'
    }[character]));
  }

  function trackBlobUrl(url) {
    if (url && url.startsWith('blob:')) temporaryBlobUrls.add(url);
    return url;
  }

  function releaseBlobUrl(url) {
    if (url && temporaryBlobUrls.has(url)) {
      URL.revokeObjectURL(url);
      temporaryBlobUrls.delete(url);
    }
  }

  function releaseAllBlobUrls() {
    temporaryBlobUrls.forEach(url => URL.revokeObjectURL(url));
    temporaryBlobUrls.clear();
  }

  function showNotice(message) {
    const notice = $('saiNotice');
    const noticeText = $('saiNoticeTxt');

    if (!notice || !noticeText) return;

    noticeText.textContent = message;
    notice.classList.add('show');
    clearTimeout(noticeTimer);
    noticeTimer = setTimeout(
      () => notice.classList.remove('show'),
      4500
    );
  }

  function isImageFile(file) {
    if (!file) return false;
    if (file.type && file.type.startsWith('image/')) return true;

    return /\.(jpe?g|png|webp|bmp|gif|heic|heif)$/i.test(file.name || '');
  }

  // ===========================
  // Onboarding guide
  // ===========================
  function showOnboardingGuide(mode, forceShow = false) {
    const storageKey =
      mode === 'scan' ? GUIDE_SCAN_KEY : GUIDE_SYMPTOM_KEY;

    try {
      if (!forceShow && localStorage.getItem(storageKey) === '1') return;
    } catch (error) {
      // Storage can be disabled; the guide should still be usable.
    }

    const title = $('saiGuideTitle');
    const body = $('saiGuideBody');
    const okButton = $('saiGuideOkBtn');

    if (!title || !body || !okButton) return;

    const guide =
      mode === 'scan'
        ? createScanGuide()
        : createSymptomGuide();

    title.innerHTML = guide.title;
    body.innerHTML = guide.steps
      .map(([number, stepTitle, description]) => `
        <div class="sai-guide-step">
          <div class="sai-guide-num">${number}</div>
          <div>
            <div class="sai-guide-title">${stepTitle}</div>
            <p class="sai-guide-desc">${description}</p>
          </div>
        </div>
      `)
      .join('');
    okButton.textContent = guide.okText;

    try {
      localStorage.setItem(storageKey, '1');
    } catch (error) {
      // Storage is optional.
    }

    if (window.bootstrap?.Modal) {
      window.bootstrap.Modal
        .getOrCreateInstance($('saiGuideModal'))
        .show();
    }
  }

  function createScanGuide() {
    const steps = IS_KM
      ? [
          ['1', 'ថត ឬជ្រើសរូបស្លឹកស្រូវ', 'ប្រើថតរូបផ្ទាល់ ឬជ្រើសរូបភាពដែលបង្ហាញកន្លែងមានជំងឺយ៉ាងច្បាស់។'],
          ['2', 'AI វិភាគ និងផ្គូផ្គងទិន្នន័យ', 'ប្រព័ន្ធនឹងវិភាគរូបភាព និងផ្គូផ្គងលទ្ធផលជាមួយប្រព័ន្ធ MySQL។'],
          ['3', 'មើលការពន្យល់ និងការថែទាំ', 'មើលការពន្យល់ វិធីព្យាបាល និងការបង្ការពីលទ្ធផល។']
        ]
      : [
          ['1', 'Take or Choose a Leaf Photo', 'Use Take Photo or Choose Photo and focus clearly on the diseased area.'],
          ['2', 'AI Analysis and Data Matching', 'The system analyzes the image and matches results with MySQL data.'],
          ['3', 'View Explanation and Care', 'Open the explanation, treatments, and prevention guidance.']
        ];

    return {
      title: `<i class="bi bi-camera-fill me-2"></i>${
        IS_KM ? 'ណែនាំរបៀបស្កេនរូបភាពដោយ AI' : 'How to Use AI Photo Scan'
      }`,
      steps,
      okText: IS_KM ? 'យល់ហើយ ចាប់ផ្ដើមស្កេន' : 'Got It, Start Scanning'
    };
  }

  function createSymptomGuide() {
    const steps = IS_KM
      ? [
          ['1', 'ជ្រើសរើសរោគសញ្ញា', 'ធីកកាតរោគសញ្ញាដែលអ្នកឃើញនៅលើស្លឹក ដើម ឬគ្រាប់ស្រូវ។'],
          ['2', 'ចុចវិនិច្ឆ័យជំងឺ', 'ចុចប៊ូតុងវិនិច្ឆ័យនៅផ្នែកខាងក្រោម។'],
          ['3', 'មើលលទ្ធផល', 'មើលជំងឺដែលត្រូវគ្នា ភាគរយ និងការណែនាំ។']
        ]
      : [
          ['1', 'Select Observed Symptoms', 'Tap the symptom cards visible on the rice plant.'],
          ['2', 'Press Diagnose', 'Tap the Diagnose button at the bottom right.'],
          ['3', 'Check Results', 'View matched diseases, confidence, and care guidance.']
        ];

    return {
      title: `<i class="bi bi-clipboard2-check-fill me-2"></i>${
        IS_KM ? 'ណែនាំរបៀបវិភាគតាមរោគសញ្ញា' : 'How to Use Symptom Diagnosis'
      }`,
      steps,
      okText: IS_KM ? 'យល់ហើយ ចាប់ផ្ដើមជ្រើសរើស' : 'Got It, Select Symptoms'
    };
  }

  // ===========================
  // Diagnosis tab switching
  // ===========================
  window.switchDiagMode = function (mode, skipSave = false) {
    const isScan = mode === 'scan';

    if (!isScan) stopCamera();

    const scanTab = $('tabScanAI');
    const symptomTab = $('tabSymptom');
    const counterBox = $('dgCounterBox');

    if (scanTab) scanTab.style.display = isScan ? 'block' : 'none';
    if (symptomTab) symptomTab.style.display = isScan ? 'none' : 'block';
    if (counterBox) counterBox.style.display = isScan ? 'none' : '';

    $('btnModeScan')?.classList.toggle('active', isScan);
    $('btnModeSymptom')?.classList.toggle('active', !isScan);

    if (!skipSave) {
      try {
        sessionStorage.setItem(STORAGE_MODE_KEY, isScan ? 'scan' : 'symptom');
        history.replaceState(
          null,
          '',
          isScan ? '#scan' : '#symptom'
        );
      } catch (error) {
        // Tab switching still works when browser storage is unavailable.
      }

      showOnboardingGuide(isScan ? 'scan' : 'symptom', false);
    }

    if (isScan) window.startScanAIStatus();
  };

  // ===========================
  // Analysis speed
  // ===========================
  function initializeAnalysisMode() {
    try {
      const savedMode = localStorage.getItem('scanai_mode');

      if (['fast', 'balanced', 'accurate'].includes(savedMode)) {
        analysisMode = savedMode;
      }
    } catch (error) {
      // Keep the default balanced mode.
    }

    updateAnalysisModeButtons();

    document.querySelectorAll('#saiModes button').forEach(button => {
      button.addEventListener('click', () => {
        if (!['fast', 'balanced', 'accurate'].includes(button.dataset.m)) return;

        analysisMode = button.dataset.m;
        updateAnalysisModeButtons();

        try {
          localStorage.setItem('scanai_mode', analysisMode);
        } catch (error) {
          // The mode remains active for the current page session.
        }

        const details = $('saiSpeedDetails');
        if (details) details.open = false;
      });
    });
  }

  function updateAnalysisModeButtons() {
    document.querySelectorAll('#saiModes button').forEach(button => {
      button.classList.toggle('on', button.dataset.m === analysisMode);
    });
  }

  // ===========================
  // AI status polling
  // ===========================
  function setStatus(statusClass, message, tooltip = '') {
    const pill = $('saiPill');
    const pillText = $('saiPillTxt');
    const retryButton = $('saiRetryBtn');

    if (pill) {
      pill.className =
        `sai-status-pill${statusClass ? ` ${statusClass}` : ''}`;
      pill.title = tooltip;
    }

    if (pillText) pillText.textContent = message;
    if (retryButton) retryButton.classList.toggle('show', statusClass === 'err');
  }

  function scheduleStatusPoll(delay) {
    clearTimeout(pollTimer);
    pollTimer = setTimeout(pollStatus, delay);
  }

  async function pollStatus() {
    try {
      const response = await fetch('/scan/api/status', {
        cache: 'no-store'
      });

      if (response.redirected) {
        aiError = IS_KM
          ? 'សម័យចូលប្រើបានផុតកំណត់ សូមចូលគណនីឡើងវិញ។'
          : 'Session expired. Please sign in again.';
        isPolling = false;
        setStatus('err', aiError);
        return;
      }

      const contentType = response.headers.get('content-type') || '';
      if (!contentType.includes('application/json')) {
        throw new Error(`HTTP ${response.status}`);
      }

      const status = await response.json();

      if (status.error) {
        aiError = status.error;
        aiReady = false;
        isPolling = false;
        setStatus(
          'err',
          `${IS_KM ? 'មានបញ្ហា: ' : 'Error: '}${status.error}`
        );
        return;
      }

      if (status.ready) {
        aiReady = true;
        aiError = null;
        isPolling = false;
        pollDelay = 900;

        const tooltip = [
          status.device,
          status.classes ? `${status.classes} classes` : ''
        ].filter(Boolean).join(' • ');

        setStatus(
          'ok',
          IS_KM ? 'AI រួចរាល់' : 'AI Ready',
          tooltip
        );
        return;
      }

      aiError = null;
      setStatus(
        '',
        IS_KM ? 'កំពុងត្រៀម AI...' : 'Preparing AI...'
      );
      scheduleStatusPoll(pollDelay);
      pollDelay = Math.min(pollDelay + 400, 3000);
    } catch (error) {
      setStatus(
        '',
        IS_KM ? 'កំពុងភ្ជាប់...' : 'Connecting...'
      );
      scheduleStatusPoll(pollDelay);
      pollDelay = Math.min(pollDelay + 500, 4000);
    }
  }

  window.startScanAIStatus = function () {
    if (aiReady || isPolling) return;

    aiError = null;
    isPolling = true;
    pollDelay = 900;
    setStatus(
      '',
      IS_KM ? 'កំពុងត្រៀម AI...' : 'Preparing AI...'
    );
    pollStatus();
  };

  async function waitForAIReady(token) {
    window.startScanAIStatus();

    while (!aiReady) {
      if (token !== clearToken) {
        throw new DOMException('Cancelled', 'AbortError');
      }
      if (aiError) throw new Error(aiError);
      await sleep(250);
    }
  }

  // ===========================
  // Camera
  // ===========================
  function stopCamera() {
    cameraStream?.getTracks().forEach(track => track.stop());
    cameraStream = null;

    const video = $('saiCamVideo');
    if (video) video.srcObject = null;

    $('saiCamModal')?.classList.remove('open');
  }

  async function openCamera() {
    if (!navigator.mediaDevices?.getUserMedia) {
      $('saiCamFile')?.click();
      return;
    }

    try {
      cameraStream?.getTracks().forEach(track => track.stop());
      cameraStream = await navigator.mediaDevices.getUserMedia({
        video: {
          facingMode: { ideal: cameraFacing },
          width: { ideal: 1280 },
          height: { ideal: 960 }
        },
        audio: false
      });

      const video = $('saiCamVideo');
      if (video) {
        video.srcObject = cameraStream;
        video.classList.toggle('mirror', cameraFacing === 'user');
      }

      $('saiCamModal')?.classList.add('open');
    } catch (error) {
      $('saiCamFile')?.click();
    }
  }

  function captureCameraFrame() {
    const video = $('saiCamVideo');
    if (!video || video.readyState < 2 || !video.videoWidth) return;

    const canvas = document.createElement('canvas');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    canvas.getContext('2d')?.drawImage(video, 0, 0);

    canvas.toBlob(blob => {
      if (!blob) return;

      stopCamera();
      handleFiles([
        new File([blob], `camera_${Date.now()}.jpg`, {
          type: 'image/jpeg'
        })
      ]);
    }, 'image/jpeg', 0.92);
  }

  // ===========================
  // Image processing
  // ===========================
  async function decodeImage(file) {
    if (typeof createImageBitmap === 'function') {
      try {
        const bitmap = await createImageBitmap(file, {
          imageOrientation: 'from-image'
        });

        return {
          source: bitmap,
          width: bitmap.width,
          height: bitmap.height,
          close: () => bitmap.close?.()
        };
      } catch (error) {
        // Fall back to an HTMLImageElement.
      }
    }

    return new Promise((resolve, reject) => {
      const objectUrl = URL.createObjectURL(file);
      const image = new Image();

      image.onload = () => resolve({
        source: image,
        width: image.naturalWidth || image.width,
        height: image.naturalHeight || image.height,
        close: () => URL.revokeObjectURL(objectUrl)
      });

      image.onerror = () => {
        URL.revokeObjectURL(objectUrl);
        reject(new Error('Image decode failed'));
      };

      image.src = objectUrl;
    });
  }

  async function shrinkImage(file, maximumDimension = 1024) {
    let decoded = null;

    try {
      decoded = await decodeImage(file);
      const scale =
        Math.min(1, maximumDimension / Math.max(decoded.width, decoded.height));

      if (scale === 1 && file.size < 450000 && file.type === 'image/jpeg') {
        return file;
      }

      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(decoded.width * scale));
      canvas.height = Math.max(1, Math.round(decoded.height * scale));

      const context = canvas.getContext('2d');
      context.fillStyle = '#fff';
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(decoded.source, 0, 0, canvas.width, canvas.height);

      const blob = await new Promise(resolve =>
        canvas.toBlob(resolve, 'image/jpeg', 0.90)
      );

      if (!blob) return file;

      const baseName = (file.name || 'leaf').replace(/\.\w+$/, '');
      return new File([blob], `${baseName}.jpg`, { type: 'image/jpeg' });
    } catch (error) {
      return file;
    } finally {
      decoded?.close();
    }
  }

  async function makeThumbnail(file, maximumDimension = 300) {
    let decoded = null;

    try {
      decoded = await decodeImage(file);
      const scale =
        Math.min(1, maximumDimension / Math.max(decoded.width, decoded.height));

      const canvas = document.createElement('canvas');
      canvas.width = Math.max(1, Math.round(decoded.width * scale));
      canvas.height = Math.max(1, Math.round(decoded.height * scale));

      const context = canvas.getContext('2d');
      context.fillStyle = '#fff';
      context.fillRect(0, 0, canvas.width, canvas.height);
      context.drawImage(decoded.source, 0, 0, canvas.width, canvas.height);

      return canvas.toDataURL('image/jpeg', 0.72);
    } catch (error) {
      return '';
    } finally {
      decoded?.close();
    }
  }

  function saveResults() {
    savedScans = savedScans.slice(0, MAX_SAVED_SCANS);

    const storageAttempts = [
      () => savedScans,
      () => savedScans.slice(0, 2),
      () => savedScans.slice(0, 1),
      () => savedScans.slice(0, 1).map(item => ({
        result: item.result,
        imgUrl: item.result?.db_image || ''
      }))
    ];

    for (const buildValue of storageAttempts) {
      try {
        sessionStorage.setItem(
          STORAGE_RESULTS_KEY,
          JSON.stringify(buildValue())
        );
        return;
      } catch (error) {
        // Try a smaller representation.
      }
    }
  }

  // ===========================
  // Scan progress and API call
  // ===========================
  function startScanProgress(stage, token) {
    const startedAt = performance.now();
    let stopped = false;

    const animate = now => {
      if (stopped || token !== clearToken || !stage.isConnected) return;

      const progress =
        92 * (1 - Math.exp(-(now - startedAt) / 1100));
      stage.style.setProperty('--p', progress.toFixed(2));
      requestAnimationFrame(animate);
    };

    requestAnimationFrame(animate);

    return async () => {
      const remaining = 550 - (performance.now() - startedAt);
      if (remaining > 0) await sleep(remaining);

      stopped = true;
      if (token === clearToken && stage.isConnected) {
        stage.style.setProperty('--p', '100');
        await sleep(140);
      }
    };
  }

  async function handleFiles(fileList) {
    const rawFiles = [...(fileList || [])];
    const imageFiles = rawFiles.filter(isImageFile);

    if (imageFiles.length === 0) {
      if (rawFiles.length > 0) {
        showNotice(
          IS_KM
            ? 'សូមជ្រើសរើសតែឯកសាររូបភាព (JPG, PNG, WEBP...) ប៉ុណ្ណោះ។'
            : 'Please select image files only (JPG, PNG, WEBP...).'
        );
      }
      return;
    }

    const token = clearToken;

    for (const file of imageFiles) {
      if (token !== clearToken) break;

      const originalBlobUrl =
        trackBlobUrl(URL.createObjectURL(file));
      const thumbnailUrl = await makeThumbnail(file);

      if (token !== clearToken) {
        releaseBlobUrl(originalBlobUrl);
        break;
      }

      const previewUrl = thumbnailUrl || originalBlobUrl;
      if (thumbnailUrl) releaseBlobUrl(originalBlobUrl);

      const group = document.createElement('div');
      group.className = 'sai-scan-group';

      const loadingCard = createLoadingCard(previewUrl);
      group.appendChild(loadingCard);
      $('saiResults').prepend(group);
      updateResultsBar();
      loadingCard.scrollIntoView({
        behavior: 'smooth',
        block: 'center'
      });

      await diagnoseFile(
        file,
        group,
        previewUrl,
        thumbnailUrl,
        token
      );
    }
  }

  function createLoadingCard(previewUrl) {
    const card = document.createElement('article');
    card.className = 'dr-card conf-mid';
    card.innerHTML = `
      <div class="sai-scan-stage">
        <img class="base" src="${escapeHtml(previewUrl)}" alt="">
        <img class="sharp" src="${escapeHtml(previewUrl)}" alt="">
        <div class="sai-scanline"></div>
        <div class="sai-scan-status">
          <span>${
            aiReady
              ? escapeHtml(SCAN_MESSAGES[0])
              : (IS_KM ? 'កំពុងរង់ចាំ AI...' : 'Waiting for AI...')
          }</span>
        </div>
      </div>
      <div>
        <div class="sai-sk" style="width:55%;height:26px"></div>
        <div class="sai-sk" style="width:35%"></div>
        <div class="sai-sk" style="width:90%"></div>
        <div class="sai-sk" style="width:75%"></div>
      </div>
      <div class="dr-score">
        <div class="dr-ring" style="--pct:0"><span>...</span></div>
        <div class="lbl">${IS_KM ? 'កំពុងវិភាគ' : 'Scanning'}</div>
      </div>`;

    return card;
  }

  async function diagnoseFile(file, group, previewUrl, thumbnailUrl, token) {
    const card = group.querySelector('.dr-card');
    const stage = card?.querySelector('.sai-scan-stage');
    const statusText = card?.querySelector('.sai-scan-status span');

    const controller = new AbortController();
    activeControllers.add(controller);

    let messageTimer = null;
    let timeoutTimer = null;

    try {
      await waitForAIReady(token);

      let messageIndex = 0;
      if (statusText) statusText.textContent = SCAN_MESSAGES[0];

      messageTimer = setInterval(() => {
        messageIndex = (messageIndex + 1) % SCAN_MESSAGES.length;
        if (statusText) statusText.textContent = SCAN_MESSAGES[messageIndex];
      }, 700);

      const finishProgress = startScanProgress(stage, token);
      const resizedFile = await shrinkImage(file, 1024);

      if (token !== clearToken) {
        throw new DOMException('Cancelled', 'AbortError');
      }

      const formData = new FormData();
      formData.append(
        'images',
        resizedFile,
        resizedFile.name || 'leaf.jpg'
      );
      formData.append('mode', analysisMode);

      timeoutTimer = setTimeout(
        () => controller.abort(),
        DIAGNOSE_TIMEOUT_MS
      );

      const response = await fetch('/scan/api/diagnose', {
        method: 'POST',
        body: formData,
        signal: controller.signal
      });

      clearTimeout(timeoutTimer);

      if (response.redirected) {
        throw new Error(
          IS_KM
            ? 'សម័យចូលប្រើបានផុតកំណត់ សូមចូលគណនីឡើងវិញ។'
            : 'Session expired. Please sign in again.'
        );
      }

      const contentType = response.headers.get('content-type') || '';
      if (!contentType.includes('application/json')) {
        throw new Error(
          `${IS_KM ? 'ម៉ាស៊ីនបម្រើមានបញ្ហា (HTTP ' : 'Server error (HTTP '}${response.status})`
        );
      }

      const data = await response.json();
      if (!response.ok) {
        throw new Error(data.error || `HTTP ${response.status}`);
      }

      clearInterval(messageTimer);
      await finishProgress();
      if (token !== clearToken) return;

      const result = Array.isArray(data.results)
        ? data.results[0]
        : null;

      renderScanGroup(group, result, previewUrl, true);

      if (result?.ok) {
        savedScans.unshift({
          result,
          imgUrl: thumbnailUrl || result.db_image || ''
        });
        saveResults();
      }
    } catch (error) {
      if (token !== clearToken) return;

      const message = error.name === 'AbortError'
        ? (
            IS_KM
              ? 'ការវិភាគប្រើពេលយូរពេក សូមសាកល្បងម្ដងទៀត។'
              : 'Scan timed out. Please try again.'
          )
        : (
            error.message ||
            (
              IS_KM
                ? 'មានបញ្ហាក្នុងការវិភាគរូបភាព។'
                : 'Unable to analyze image.'
            )
          );

      group.innerHTML = `
        <article class="dr-card conf-low sai-err-card">
          <div class="dr-advice advice-low" style="grid-column:1/-1">
            <i class="bi bi-exclamation-triangle-fill"></i>
            <div>${escapeHtml(message)}</div>
          </div>
        </article>`;
      updateResultsBar();
    } finally {
      clearInterval(messageTimer);
      clearTimeout(timeoutTimer);
      activeControllers.delete(controller);
    }
  }

  // ===========================
  // Result card rendering
  // ===========================
  function severityBadge(severity) {
    if (!severity) return '';

    if (severity.includes('Very high') || severity.includes('ខ្ពស់ណាស់')) {
      return `<span class="dr-pill sev-vhigh"><i class="bi bi-exclamation-octagon-fill"></i>${escapeHtml(severity)}</span>`;
    }
    if (severity.includes('High') || severity.includes('ខ្ពស់')) {
      return `<span class="dr-pill sev-high"><i class="bi bi-exclamation-circle-fill"></i>${escapeHtml(severity)}</span>`;
    }
    if (severity.includes('Medium') || severity.includes('មធ្យម')) {
      return `<span class="dr-pill sev-medium"><i class="bi bi-exclamation-triangle-fill"></i>${escapeHtml(severity)}</span>`;
    }

    return `<span class="dr-pill sev-low"><i class="bi bi-check-circle-fill"></i>${escapeHtml(severity)}</span>`;
  }

  function makeImageBlock(imageUrl, title) {
    if (!imageUrl) {
      return `<div class="dr-img empty"><div><i class="bi bi-image"></i>${escapeHtml(TXT.no_image || '')}</div></div>`;
    }

    return `
      <button type="button" class="dr-img"
        data-bs-toggle="modal" data-bs-target="#imageModal"
        data-img-src="${escapeHtml(imageUrl)}"
        data-img-title="${escapeHtml(title)}">
        <img src="${escapeHtml(imageUrl)}" alt="${escapeHtml(title)}" loading="lazy">
        <span class="zoom"><i class="bi bi-arrows-fullscreen"></i></span>
      </button>`;
  }

  function attachImageFallback(card) {
    const image = card.querySelector('.dr-img img');
    if (!image) return;

    image.addEventListener('error', () => {
      const button = image.closest('.dr-img');
      if (!button) return;

      const empty = document.createElement('div');
      empty.className = 'dr-img empty';
      empty.innerHTML =
        `<div><i class="bi bi-image"></i>${escapeHtml(TXT.no_image || '')}</div>`;
      button.replaceWith(empty);
    }, { once: true });
  }

  function animateConfidenceRing(card) {
    requestAnimationFrame(() => {
      const ring = card.querySelector('.dr-ring');
      if (ring?.dataset.pct) {
        ring.style.setProperty('--pct', ring.dataset.pct);
      }
    });
  }

  function buildDiseaseCard(result, imageUrl, isBest) {
    const card = document.createElement('article');
    const confidence =
      Math.min(Math.max(Number(result.conf || 0), 0), MAX_CONF_RATIO);
    const percentage = (confidence * 100).toFixed(1);
    const level =
      !result.uncertain && confidence >= 0.70
        ? 'high'
        : !result.uncertain && confidence >= 0.40
          ? 'mid'
          : 'low';
    const confidenceLabel =
      level === 'high'
        ? TXT.high_conf
        : level === 'mid'
          ? TXT.mid_conf
          : TXT.low_conf;
    const displayImage = imageUrl || result.db_image || '';

    if (!isBest) card.style.marginTop = '14px';

    if (result.is_healthy) {
      const title = IS_KM ? 'ស្រូវមានសុខភាពល្អ' : 'Healthy Rice';
      card.className = 'dr-card conf-high';
      card.innerHTML = `
        <span class="dr-best"><i class="bi bi-check-circle-fill"></i> ${title}</span>
        ${makeImageBlock(displayImage, title)}
        <div>
          <h4 class="dr-name">${title}</h4>
          <div class="dr-name-en">${
            IS_KM ? 'Healthy Rice' : 'ស្រូវមានសុខភាពល្អ'
          }</div>
          <span class="dr-pill sev-low">
            <i class="bi bi-shield-check"></i>
            ${IS_KM ? 'គ្មានជំងឺ' : 'No Disease'}
          </span>
          <div class="dr-advice advice-high">
            <i class="bi bi-check-circle-fill"></i>
            <div>
              <div class="fw-semibold">${
                IS_KM
                  ? 'ដើម និងស្លឹកស្រូវរបស់អ្នកមើលទៅមានសុខភាពល្អ មិនត្រូវការប្រើថ្នាំព្យាបាលទេ។'
                  : 'Your rice appears healthy and requires no treatment.'
              }</div>
            </div>
          </div>
        </div>
        <div class="dr-score">
          <div class="dr-ring" data-pct="${percentage}">
            <span>${percentage}%</span>
          </div>
          <div class="lbl">${escapeHtml(confidenceLabel || '')}</div>
        </div>`;

      attachImageFallback(card);
      animateConfidenceRing(card);
      return card;
    }

    const title = IS_KM
      ? (result.name_kh || result.name)
      : (result.name_eng || result.name_kh || result.name);
    const subtitle = IS_KM
      ? (result.name_eng || '')
      : (result.name_kh || '');
    const topBadge = isBest
      ? `<span class="dr-best"><i class="bi bi-trophy-fill"></i> ${escapeHtml(TXT.best_match || '')}</span>`
      : `<span class="sai-sim-badge"><i class="bi bi-layers-half"></i> ${
          IS_KM ? 'ជំងឺដែលអាចស្រដៀង' : 'Possible Similar Disease'
        }</span>`;

    card.className = `dr-card conf-${level}`;

    let adviceHtml = '';
    if (isBest && result.uncertain) {
      adviceHtml = `
        <div class="dr-advice advice-low">
          <i class="bi bi-question-circle-fill"></i>
          <div class="fw-semibold">${
            IS_KM
              ? 'កម្រិតជឿទុកចិត្តទាប — សូមថតរូបជិតៗ និងច្បាស់ជាងនេះ។'
              : 'Low confidence — please retake a closer, clearer photo.'
          }</div>
        </div>`;
    } else if (result.recommendation?.message) {
      const icon =
        level === 'high'
          ? 'bi-check-circle-fill'
          : level === 'mid'
            ? 'bi-exclamation-triangle-fill'
            : 'bi-question-circle-fill';
      adviceHtml = `
        <div class="dr-advice advice-${level}">
          <i class="bi ${icon}"></i>
          <div>
            <div class="fw-semibold">${escapeHtml(result.recommendation.message)}</div>
            ${
              result.recommendation.warning
                ? `<div class="warn">${escapeHtml(result.recommendation.warning)}</div>`
                : ''
            }
          </div>
        </div>`;
    }

    // let treatmentHtml = '';
    // if (result.recommended_treatment?.method) {
    //   const treatment = result.recommended_treatment;
    //   treatmentHtml = `
    //     <div class="dr-treat">
    //       <div class="head">
    //         <i class="bi bi-capsule-pill"></i>
    //         ${escapeHtml(TXT.rec_treat || '')}:
    //         <span class="fw-normal text-dark">${escapeHtml(treatment.method)}</span>
    //       </div>
    //       ${treatment.image
    //         ? `<img class="dr-treatment-image" src="${escapeHtml(treatment.image)}" alt="${escapeHtml(treatment.method)}">`
    //         : ''}
    //       <div class="meta">
    //         ${escapeHtml(TXT.confidence || '')} ${percentage}% ${
    //           escapeHtml(TXT.min_cf * 100 || '')
    //         } ${Number(treatment.min_cf || 0).toFixed(1)}%.
    //       </div>
    //       ${treatment.active_ingredient && treatment.active_ingredient !== 'N/A'
    //         ? `<div class="meta">${escapeHtml(TXT.active_ing || '')}: <code>${escapeHtml(treatment.active_ingredient)}</code></div>`
    //         : ''}
    //       ${treatment.safety_precautions
    //         ? `<div class="meta">${escapeHtml(TXT.safety || '')}: ${escapeHtml(treatment.safety_precautions)}</div>`
    //         : ''}
    //     </div>`;
    // }
    let treatmentHtml = [].concat(result.recommended_treatment || [])
    .filter(treatment => treatment?.method)
    .map(treatment => {
        const base = window.SAI_CONFIG?.treatmentImgBase || '/static/images/treatments/';
        const treatmentImage = String(treatment.image || '').trim();
        const imageSrc = !treatmentImage ? ''
          : /^https?:\/\//.test(treatmentImage) || treatmentImage.startsWith('/')
            ? treatmentImage
            : base + encodeURI(treatmentImage);

        const hasIngredient = treatment.active_ingredient && treatment.active_ingredient !== 'N/A';
        const hasPhi = treatment.phi_days != null && treatment.phi_days !== '' && treatment.phi_days !== 'N/A';

        return `
        <div class="dr-treat">
            <div class="head">
            <i class="bi bi-capsule-pill"></i>
            ${escapeHtml(TXT.rec_treat || '')}:
            <span class="fw-normal text-dark">${escapeHtml(treatment.method)}</span>
            </div>
            ${imageSrc
              ? `<img class="dr-treatment-image" src="${escapeHtml(imageSrc)}" alt="${escapeHtml(treatment.method)}" loading="lazy" onerror="this.style.display='none'">`
              : ''}
            <div class="meta">
            ${escapeHtml(TXT.confidence || '')} ${percentage}% |
            ${escapeHtml(TXT.min_cf || '')} ${(Number(treatment.min_cf || 0) * 100).toFixed(1)}%.
            ${escapeHtml(TXT.treatment_selection || '')}
            </div>
            ${TXT.scan_ai_treatment_note
              ? `<div class="meta sai-treatment-note"><i class="bi bi-info-circle-fill"></i> ${escapeHtml(TXT.scan_ai_treatment_note)}</div>`
              : ''}
            <div class="meta">
            ${hasIngredient ? `${escapeHtml(TXT.active_ing || '')}: <code>${escapeHtml(treatment.active_ingredient)}</code>` : ''}
            ${hasPhi ? `&nbsp;|&nbsp; ${escapeHtml(TXT.phi || '')}: <strong>${escapeHtml(treatment.phi_days)} ${escapeHtml(TXT.days || '')}</strong>` : ''}
            </div>
            ${treatment.safety_precautions ? `<div class="meta">${escapeHtml(TXT.safety || '')}: ${escapeHtml(treatment.safety_precautions)}</div>` : ''}
        </div>`;
    })
    .join('');

    let actionsHtml = '';
    if (result.explain_url || result.treatment_url || result.prevention_url) {
      actionsHtml = '<div class="dr-actions">';
      if (result.explain_url) {
        actionsHtml += `<a href="${escapeHtml(result.explain_url)}" class="dr-btn primary"><i class="bi bi-info-circle"></i> ${escapeHtml(TXT.explanation || '')}</a>`;
      }
      if (result.treatment_url) {
        actionsHtml += `<a href="${escapeHtml(result.treatment_url)}" class="dr-btn"><i class="bi bi-capsule"></i> ${escapeHtml(TXT.treatments || '')}</a>`;
      }
      if (result.prevention_url) {
        actionsHtml += `<a href="${escapeHtml(result.prevention_url)}" class="dr-btn"><i class="bi bi-shield-check"></i> ${escapeHtml(TXT.prevention || '')}</a>`;
      }
      actionsHtml += '</div>';
    } else {
      actionsHtml = `<div class="sai-unmatched-note"><i class="bi bi-database-exclamation me-1"></i>${
        IS_KM
          ? 'ជំងឺនេះមិនទាន់ត្រូវបានបញ្ចូលក្នុង MySQL នៅឡើយទេ។'
          : 'This disease is not yet registered in MySQL.'
      }</div>`;
    }

    card.innerHTML = `
      ${topBadge}
      ${makeImageBlock(displayImage, title)}
      <div>
        <h4 class="dr-name">${escapeHtml(title)}</h4>
        ${subtitle ? `<div class="dr-name-en">${escapeHtml(subtitle)}</div>` : ''}
        ${severityBadge(result.severity_level)}
        ${adviceHtml}
        ${treatmentHtml}
        ${actionsHtml}
      </div>
      <div class="dr-score">
        <div class="dr-ring" data-pct="${percentage}">
          <span>${percentage}%</span>
        </div>
        <div class="lbl">${escapeHtml(confidenceLabel || '')}</div>
      </div>`;

    attachImageFallback(card);
    animateConfidenceRing(card);
    return card;
  }

  function renderScanGroup(group, result, userImageUrl, shouldScroll) {
    group.innerHTML = '';

    if (!result?.ok) {
      group.innerHTML = `
        <article class="dr-card conf-low sai-err-card">
          <div class="dr-advice advice-low" style="grid-column:1/-1">
            <i class="bi bi-exclamation-triangle-fill"></i>
            <div>${escapeHtml(result?.error || 'Error')}</div>
          </div>
        </article>`;
      updateResultsBar();
      return;
    }

    const primaryCard = buildDiseaseCard(
      result,
      userImageUrl,
      true
    );
    group.appendChild(primaryCard);

    const similarCards = Array.isArray(result.similar_cards)
      ? result.similar_cards
      : [];

    if (similarCards.length > 0) {
      const divider = document.createElement('div');
      divider.className = 'sai-sim-divider';
      divider.innerHTML =
        `<i class="bi bi-diagram-3 text-success"></i>
         <span>${
           IS_KM
             ? 'ជំងឺផ្សេងទៀតដែលអាចស្រដៀង'
             : 'Other Possible Similar Diseases'
         }</span>`;
      group.appendChild(divider);

      similarCards.forEach(similarResult => {
        group.appendChild(
          buildDiseaseCard(
            similarResult,
            similarResult.db_image || '',
            false
          )
        );
      });
    }

    updateResultsBar();
    if (shouldScroll) {
      primaryCard.scrollIntoView({
        behavior: 'smooth',
        block: 'center'
      });
    }
  }

  function updateResultsBar() {
    const results = $('saiResults');
    if (!results) return;

    const resultCount = results.querySelectorAll(
      'article.dr-card:not(.sai-err-card)'
    ).length;

    const count = $('saiCount');
    if (count) count.textContent = String(resultCount);

    $('saiResBar')?.classList.toggle(
      'show',
      results.children.length > 0
    );
  }

  function clearResults() {
    clearToken++;

    activeControllers.forEach(controller => controller.abort());
    activeControllers.clear();
    releaseAllBlobUrls();

    if ($('saiResults')) $('saiResults').innerHTML = '';
    savedScans = [];

    try {
      sessionStorage.removeItem(STORAGE_RESULTS_KEY);
    } catch (error) {
      // Clearing visible results is still useful if storage is unavailable.
    }

    updateResultsBar();
  }

  // ===========================
  // Event wiring
  // ===========================
  function initializeEvents() {
    $('saiShowScanGuide')?.addEventListener(
      'click',
      () => showOnboardingGuide('scan', true)
    );

    $('saiRetryBtn')?.addEventListener('click', () => {
      aiReady = false;
      aiError = null;
      isPolling = false;
      window.startScanAIStatus();
    });

    $('saiPick')?.addEventListener('click', event => {
      event.stopPropagation();
      $('saiFile')?.click();
    });

    $('saiFile')?.addEventListener('change', event => {
      handleFiles(event.target.files);
      event.target.value = '';
    });

    $('saiCam')?.addEventListener('click', event => {
      event.stopPropagation();
      openCamera();
    });

    $('saiCamClose')?.addEventListener('click', stopCamera);
    $('saiCamModal')?.addEventListener('click', event => {
      if (event.target === $('saiCamModal')) stopCamera();
    });
    $('saiCamSwitch')?.addEventListener('click', () => {
      cameraFacing =
        cameraFacing === 'environment' ? 'user' : 'environment';
      openCamera();
    });
    $('saiCamNative')?.addEventListener('click', () => {
      stopCamera();
      $('saiCamFile')?.click();
    });
    $('saiCamSnap')?.addEventListener('click', captureCameraFrame);

    $('saiCamFile')?.addEventListener('change', event => {
      handleFiles(event.target.files);
      event.target.value = '';
    });

    $('saiClear')?.addEventListener('click', clearResults);

    const dropArea = $('saiDrop');
    dropArea?.addEventListener('dragenter', event => {
      event.preventDefault();
      dragDepth++;
      dropArea.classList.add('over');
    });
    dropArea?.addEventListener('dragover', event => {
      event.preventDefault();
    });
    dropArea?.addEventListener('dragleave', event => {
      event.preventDefault();
      dragDepth = Math.max(0, dragDepth - 1);
      if (dragDepth === 0) dropArea.classList.remove('over');
    });
    dropArea?.addEventListener('drop', event => {
      event.preventDefault();
      dragDepth = 0;
      dropArea.classList.remove('over');
      if (event.dataTransfer?.files) handleFiles(event.dataTransfer.files);
    });

    document.addEventListener('keydown', event => {
      if (
        event.key === 'Escape' &&
        $('saiCamModal')?.classList.contains('open')
      ) {
        stopCamera();
      }
    });
    document.addEventListener('visibilitychange', () => {
      if (document.hidden) stopCamera();
    });
    window.addEventListener('pagehide', stopCamera);
  }

  // ===========================
  // Initialize page
  // ===========================
  function initialize() {
    initializeAnalysisMode();
    initializeEvents();

    let activeMode = 'symptom';
    try {
      activeMode =
        location.hash === '#scan'
          ? 'scan'
          : location.hash === '#symptom'
            ? 'symptom'
            : (sessionStorage.getItem(STORAGE_MODE_KEY) || 'symptom');
    } catch (error) {
      activeMode =
        location.hash === '#scan' ? 'scan' : 'symptom';
    }

    window.switchDiagMode(activeMode, true);
    setTimeout(
      () => showOnboardingGuide(activeMode, false),
      350
    );

    try {
      const savedResults =
        JSON.parse(sessionStorage.getItem(STORAGE_RESULTS_KEY) || '[]');

      if (Array.isArray(savedResults)) {
        savedScans = savedResults.slice(0, MAX_SAVED_SCANS);

        savedScans.forEach(entry => {
          if (!entry?.result) return;

          const group = document.createElement('div');
          group.className = 'sai-scan-group';
          $('saiResults')?.appendChild(group);
          renderScanGroup(
            group,
            entry.result,
            entry.imgUrl || '',
            false
          );
        });
      }
    } catch (error) {
      try {
        sessionStorage.removeItem(STORAGE_RESULTS_KEY);
      } catch (storageError) {
        // Ignore storage cleanup errors.
      }
    }
  }

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initialize, {
      once: true
    });
  } else {
    initialize();
  }
})();
