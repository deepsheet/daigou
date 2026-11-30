/* SnapGlobal：导航交互（无框架、无构建） */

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
})();
