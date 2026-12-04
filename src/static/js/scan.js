/* SnapGlobal：拍照识货前端逻辑（无框架、无构建） */

(function () {
    'use strict';

    var root = document.getElementById('scanner');
    if (!root) return;

    var cfg = {
        lang: root.dataset.lang || 'en',
        maxMb: parseFloat(root.dataset.maxMb || '10'),
        currencySymbol: root.dataset.currencySymbol || '$',
        currencyRate: parseFloat(root.dataset.currencyRate || '1'),
        currencyDecimals: parseInt(root.dataset.currencyDecimals || '2', 10),
        msgShare: root.dataset.msgShare || 'Share',
        msgCopied: root.dataset.msgCopied || 'Copied',
        status: {
            uploading: root.dataset.statusUploading,
            analyzing: root.dataset.statusAnalyzing,
            searching: root.dataset.statusSearching,
            done: root.dataset.statusDone
        },
        errors: {
            generic: root.dataset.errorGeneric,
            type: root.dataset.errorType,
            size: root.dataset.errorSize,
            rate: root.dataset.errorRate,
            network: root.dataset.errorNetwork
        },
        labels: {
            cheapest: root.dataset.badgeCheapest,
            item: root.dataset.labelItem,
            shipping: root.dataset.labelShipping,
            total: root.dataset.labelTotal,
            rating: root.dataset.labelRating,
            sold: root.dataset.labelSold,
            view: root.dataset.btnView,
            payNow: root.dataset.payNow,
            checkoutBase: root.dataset.checkoutBase,
            detailBase: root.dataset.detailBase,
            mockProduct: root.dataset.badgeMockProduct,
            subcatOnly: root.dataset.subcatOnly || 'Only {label}',
            noteFallback: root.dataset.noteFallback
        }
    };

    function money(usd) {
        var value = (parseFloat(usd) || 0) * cfg.currencyRate;
        return cfg.currencySymbol + value.toFixed(cfg.currencyDecimals);
    }

    var dropzone = document.getElementById('dropzone');
    var previewWrap = document.getElementById('preview-wrap');
    var previewImg = document.getElementById('preview-img');
    var retryBtn = document.getElementById('retry-btn');
    var statusBox = document.getElementById('status');
    var statusText = document.getElementById('status-text');
    var errorBox = document.getElementById('error');
    var errorText = document.getElementById('error-text');
    var resultBox = document.getElementById('result');
    var inputs = [document.getElementById('photo-camera'), document.getElementById('photo-file')];
    var busy = false;

    function esc(text) {
        return String(text == null ? '' : text)
            .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;')
            .replace(/"/g, '&quot;').replace(/'/g, '&#39;');
    }

    function show(el, visible) {
        el.hidden = !visible;
    }

    function setStatus(text) {
        statusText.textContent = text;
        show(statusBox, true);
    }

    function setError(message) {
        errorText.textContent = message;
        show(errorBox, true);
        show(statusBox, false);
    }

    function resetView() {
        show(errorBox, false);
        show(resultBox, false);
        show(statusBox, false);
        show(previewWrap, false);
        previewImg.removeAttribute('src');
        document.getElementById('product-grid').innerHTML = '';
    }

    /* ---------- 客户端压缩：长边 ≤1600，JPEG 0.85，省流量也省模型 token ---------- */
    function compress(file) {
        return new Promise(function (resolve, reject) {
            var url = URL.createObjectURL(file);
            var img = new Image();
            img.onload = function () {
                var maxSide = 1600;
                var scale = Math.min(1, maxSide / Math.max(img.width, img.height));
                var canvas = document.createElement('canvas');
                canvas.width = Math.round(img.width * scale);
                canvas.height = Math.round(img.height * scale);
                canvas.getContext('2d').drawImage(img, 0, 0, canvas.width, canvas.height);
                canvas.toBlob(function (blob) {
                    URL.revokeObjectURL(url);
                    if (!blob) return reject(new Error('compress failed'));
                    resolve(blob);
                }, 'image/jpeg', 0.85);
            };
            img.onerror = function () {
                URL.revokeObjectURL(url);
                reject(new Error('decode failed'));
            };
            img.src = url;
        });
    }

    function handleFile(file) {
        if (busy || !file) return;
        if (!/^image\/(jpeg|png|webp)$/.test(file.type)) {
            setError(cfg.errors.type);
            return;
        }
        if (file.size > cfg.maxMb * 1024 * 1024) {
            setError(cfg.errors.size);
            return;
        }

        resetView();
        show(dropzone, false);
        previewImg.src = URL.createObjectURL(file);
        show(previewWrap, true);
        busy = true;
        setStatus(cfg.status.uploading);

        // 上传耗时不可见，用文案轮播让等待有反馈
        var phase = 0;
        var phaseTimer = window.setInterval(function () {
            phase = Math.min(phase + 1, 2);
            var texts = [cfg.status.analyzing, cfg.status.searching];
            setStatus(texts[Math.max(0, phase - 1)]);
        }, 1400);

        compress(file).then(function (blob) {
            var form = new FormData();
            form.append('photo', blob, 'photo.jpg');
            return fetch('/api/scan', { method: 'POST', body: form });
        }).then(function (resp) {
            return resp.json().catch(function () { return {}; }).then(function (data) {
                return { ok: resp.ok, status: resp.status, data: data };
            });
        }).then(function (res) {
            window.clearInterval(phaseTimer);
            busy = false;
            if (!res.ok || !res.data.ok) {
                var code = (res.data && res.data.error) || '';
                if (code === 'rate_limited') return setError(cfg.errors.rate);
                if (code === 'too_large') return setError(cfg.errors.size);
                if (code === 'bad_type' || code === 'no_file') return setError(cfg.errors.type);
                return setError(cfg.errors.generic);
            }
            setStatus(cfg.status.done);
            window.setTimeout(function () { show(statusBox, false); }, 600);
            render(res.data);
        }).catch(function () {
            window.clearInterval(phaseTimer);
            busy = false;
            setError(cfg.errors.generic);
        });
    }

    /* ---------- 渲染结果 ---------- */
    function render(payload) {
        var detected = payload.detected || {};
        var products = payload.products || [];

        var modeBadge = document.getElementById('mode-badge');
        var modeLabels = { dashscope: 'Qwen VL', zhipu: 'GLM-4V', openai: 'OpenAI Vision', custom: 'Vision' };
        modeBadge.textContent = modeLabels[payload.mode] || 'Demo';
        document.getElementById('elapsed').textContent = (payload.meta && payload.meta.elapsed
            ? payload.meta.elapsed + 's' : '');

        document.getElementById('detected-title').textContent =
            (cfg.lang === 'zh'
                ? (detected.title_zh || detected.title_en)
                : detected.title_en) || detected.category || '';

        var attrs = [];
        if (detected.category) attrs.push(detected.category);
        if (detected.brand) attrs.push(detected.brand);
        if (detected.color) attrs.push(detected.color);
        if (detected.material) attrs.push(detected.material);
        if (payload.meta && payload.meta.subcategory_label && cfg.labels.subcatOnly) {
            attrs.push(cfg.labels.subcatOnly.replace('{label}', payload.meta.subcategory_label));
        }
        if (typeof detected.confidence === 'number') {
            attrs.push(Math.round(detected.confidence * 100) + '%');
        }
        document.getElementById('detected-attrs').innerHTML = attrs.map(function (a) {
            return '<span class="pill pill-muted">' + esc(a) + '</span>';
        }).join(' ');

        var keywords = (cfg.lang === 'zh' ? detected.keywords_zh : detected.keywords_en) || [];
        document.getElementById('keyword-chips').innerHTML = keywords.map(function (k) {
            return '<span class="chip">' + esc(k) + '</span>';
        }).join('');

        document.getElementById('result-count').textContent = String(products.length);
        var mockNote = document.getElementById('mock-note');
        if (payload.mode === 'mock') {
            mockNote.hidden = false;
        } else if (payload.mode === 'mock-fallback') {
            mockNote.textContent = cfg.labels.noteFallback;
            mockNote.hidden = false;
        } else {
            mockNote.hidden = true;
        }

        var grid = document.getElementById('product-grid');
        grid.innerHTML = products.map(function (p) {
            var title = cfg.lang === 'zh'
                ? p.title_zh
                : ((p.title_i18n && p.title_i18n[cfg.lang]) || p.title_en || p.title_zh);
            var seller = cfg.lang === 'zh' ? (p.seller_zh || p.seller_en) : (p.seller_en || p.seller_zh);
            var platformClass = p.platform === 'pdd' ? 'platform-pdd' : 'platform-taobao';
            var platformName = cfg.lang === 'zh' ? (p.platform_name_zh || p.platform_name) : p.platform_name;
            return '' +
                '<article class="product-card' + (p.cheapest ? ' is-cheapest' : '') + '">' +
                    (p.cheapest ? '<span class="ribbon">' + esc(cfg.labels.cheapest) + '</span>' : '') +
                    '<a class="product-thumb ' + platformClass + '" href="' +
                        esc((cfg.labels.detailBase || '/product/').replace('__ID__', p.id)) + '" title="' + esc(title) + '">' +
                        '<span class="thumb-fallback">' + esc(p.emoji) + '</span>' +
                        '<img class="thumb-photo" src="' + esc(p.image || '') + '" alt="" loading="lazy" onerror="this.remove()">' +
                    '</a>' +
                    '<div class="product-body">' +
                        '<div class="product-platform">' +
                            '<span class="tag ' + platformClass + '">' + esc(platformName) + '</span>' +
                            '<span class="muted small">' +
                                esc(seller) + ' · ' + esc(p.rating) + '★ · ' +
                                esc(p.sold) + ' ' + esc(cfg.labels.sold) +
                            '</span>' +
                        '</div>' +
                        '<h3 class="product-title"><a href="' +
                            esc((cfg.labels.detailBase || '/product/').replace('__ID__', p.id)) + '">' +
                            esc(title) + '</a></h3>' +
                        '<dl class="price-list">' +
                            '<div><dt>' + esc(cfg.labels.item) + '</dt><dd>' + money(p.price_usd) + '</dd></div>' +
                            '<div><dt>' + esc(cfg.labels.shipping) + '</dt><dd>' + money(p.ship_usd) + '</dd></div>' +
                            '<div class="price-total"><dt>' + esc(cfg.labels.total) + '</dt><dd>' + money(p.total_usd) + '</dd></div>' +
                        '</dl>' +
                        '<a class="btn btn-primary btn-sm product-cta" href="' +
                            esc((cfg.labels.checkoutBase || '/checkout/').replace('__ID__', p.id)) + '">' +
                            esc(cfg.labels.payNow) +
                        '</a>' +
                    '</div>' +
                '</article>';
        }).join('');

        show(resultBox, true);

        var shareRow = document.getElementById('result-share');
        var shareInput = document.getElementById('share-url-input');
        if (shareRow && shareInput && result.scan_id) {
            shareInput.value = location.origin + '/scan/' + result.scan_id;
            show(shareRow, true);
        }
    }

    /* ---------- 事件绑定 ---------- */
    inputs.forEach(function (input) {
        if (!input) return;
        input.addEventListener('change', function () {
            handleFile(input.files && input.files[0]);
            input.value = '';
        });
    });

    var copyShare = document.getElementById('copy-share-link');
    if (copyShare) {
        copyShare.addEventListener('click', function () {
            var input = document.getElementById('share-url-input');
            if (!input) return;
            input.select();
            try { document.execCommand('copy'); } catch (e) {}
            copyShare.textContent = cfg.msgCopied;
        });
    }

    if (retryBtn) {
        retryBtn.addEventListener('click', function () {
            resetView();
            show(dropzone, true);
        });
    }

    ['dragenter', 'dragover'].forEach(function (name) {
        dropzone.addEventListener(name, function (event) {
            event.preventDefault();
            dropzone.classList.add('is-dragging');
        });
    });
    ['dragleave', 'drop'].forEach(function (name) {
        dropzone.addEventListener(name, function (event) {
            event.preventDefault();
            dropzone.classList.remove('is-dragging');
        });
    });
    dropzone.addEventListener('drop', function (event) {
        var file = event.dataTransfer && event.dataTransfer.files && event.dataTransfer.files[0];
        handleFile(file);
    });

    // 关键词搜索结果：服务端已经把 payload 塞进来了，直接渲染
    if (window.__SCAN_INITIAL__) {
        show(dropzone, false);
        render(window.__SCAN_INITIAL__);
    }
})();
