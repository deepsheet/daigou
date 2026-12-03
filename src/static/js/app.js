/* SnapGlobal：导航 / 主题切换 / 橱窗交互（无框架、无构建） */

(function () {
    'use strict';

    // 移动端汉堡菜单
    var navToggle = document.getElementById('nav-toggle');
    var nav = document.getElementById('nav');
    if (navToggle && nav) {
        navToggle.addEventListener('click', function () {
            nav.classList.toggle('open');
        });
    }

    /* ---------- 亮 / 暗主题切换 ---------- */
    var themeBtn = document.getElementById('theme-toggle');
    if (themeBtn) {
        var root = document.documentElement;
        var icon = themeBtn.querySelector('.theme-icon');

        var syncTheme = function () {
            var light = root.getAttribute('data-theme') === 'light';
            icon.textContent = light ? '☀️' : '🌙';
            themeBtn.setAttribute('aria-pressed', light ? 'true' : 'false');
        };

        themeBtn.addEventListener('click', function () {
            var light = root.getAttribute('data-theme') === 'light';
            if (light) {
                root.removeAttribute('data-theme');
            } else {
                root.setAttribute('data-theme', 'light');
            }
            try {
                localStorage.setItem('snapglobal-theme', light ? 'dark' : 'light');
            } catch (e) { /* 隐私模式忽略 */ }
            syncTheme();
        });

        syncTheme();
    }

    /* ---------- 橱窗：指针停在哪张卡片，哪张就定住，其余继续滚 ---------- */
    (function pinCards() {
        var tracks = document.querySelectorAll('.rail-track');
        if (!tracks.length) return;
        if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) return;

        var rafId = null;
        var active = null;

        function translateX(el) {
            var value = window.getComputedStyle(el).transform;
            if (!value || value === 'none') return 0;
            var match = value.match(/matrix3d\(([^)]+)\)/);
            if (match) return parseFloat(match[1].split(',')[12]);
            match = value.match(/matrix\(([^)]+)\)/);
            if (match) return parseFloat(match[1].split(',')[4]);
            return 0;
        }

        function frame() {
            if (!active) return;
            var current = translateX(active.track);
            var delta = current - active.base;
            // 动画每循环一次 tx 会跳一整份宽度，跟着修正基准，卡片才不会抖
            if (Math.abs(delta) > active.copyWidth / 2) {
                active.base += delta > 0 ? active.copyWidth : -active.copyWidth;
                delta = current - active.base;
            }
            active.card.style.transform = 'translateX(' + (-delta) + 'px) translateY(-2px)';
            rafId = requestAnimationFrame(frame);
        }

        function pin(track, card) {
            if (active) unpin(active.card);
            card.classList.add('is-pinned');
            active = {
                track: track,
                card: card,
                base: translateX(track),
                copyWidth: track.scrollWidth / 2 || 1
            };
            rafId = requestAnimationFrame(frame);
        }

        function unpin(card) {
            if (!active || active.card !== card) return;
            window.cancelAnimationFrame(rafId);
            card.classList.remove('is-pinned');
            card.style.transition = 'transform .32s ease-out';
            card.style.transform = '';
            window.setTimeout(function () { card.style.transition = ''; }, 360);
            active = null;
        }

        Array.prototype.forEach.call(tracks, function (track) {
            var cards = track.querySelectorAll('.deal-card');
            Array.prototype.forEach.call(cards, function (card) {
                card.addEventListener('pointerenter', function () { pin(track, card); });
                card.addEventListener('pointerleave', function () { unpin(card); });
                card.addEventListener('pointercancel', function () { unpin(card); });
            });
        });

        // 页面隐藏时自动松开，省掉看不见的 rAF
        document.addEventListener('visibilitychange', function () {
            if (document.hidden && active) unpin(active.card);
        });
    })();
})();

/* ---------- UTC 时间 → 浏览器本地时区 ---------- */
(function () {
    function localizeTimes(root) {
        var nodes = (root || document).querySelectorAll('time.js-time[datetime]');
        for (var i = 0; i < nodes.length; i++) {
            var node = nodes[i];
            var date = new Date(node.getAttribute('datetime'));
            if (isNaN(date.getTime())) continue;
            try {
                node.textContent = date.toLocaleString(undefined, {
                    dateStyle: 'medium', timeStyle: 'short'
                });
            } catch (err) {
                node.textContent = date.toLocaleString();
            }
        }
    }
    if (document.readyState === 'loading') {
        document.addEventListener('DOMContentLoaded', function () { localizeTimes(document); });
    } else {
        localizeTimes(document);
    }
    window.dgLocalizeTimes = localizeTimes;
})();
