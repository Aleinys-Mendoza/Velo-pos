/**
 * Main Application JS - General POS interactions
 */
document.addEventListener('DOMContentLoaded', () => {
    // Sidebar Mobile Toggle
    const menuToggle = document.getElementById('menuToggle');
    const sidebar = document.querySelector('.app-sidebar');

    if (menuToggle && sidebar) {
        menuToggle.addEventListener('click', (e) => {
            e.stopPropagation();
            sidebar.classList.toggle('open');
        });

        // Close sidebar when clicking outside of it on mobile
        document.addEventListener('click', (e) => {
            if (sidebar.classList.contains('open') && !sidebar.contains(e.target) && e.target !== menuToggle) {
                sidebar.classList.remove('open');
            }
        });
    }
});

/**
 * Modal Utilities
 */
const ModalUtil = {
    open(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.add('open');
            document.body.style.overflow = 'hidden';
        }
    },
    close(modalId) {
        const modal = document.getElementById(modalId);
        if (modal) {
            modal.classList.remove('open');
            document.body.style.overflow = '';
        }
    }
};

// Global exports
window.ModalUtil = ModalUtil;

(function () {
    let scanBuffer = '';
    let scanLastAt = 0;

    document.addEventListener('keydown', (e) => {
        const searchInput = document.getElementById('posSearch');
        if (e.target === searchInput) return;
        const now = Date.now();

        if (e.key === 'Enter') {
            const code = scanBuffer.trim();
            scanBuffer = '';
            if (code.length >= 4 && now - scanLastAt < 120) {
                if (typeof window.POSAddByBarcode === 'function') {
                    e.preventDefault();
                    window.POSAddByBarcode(code);
                } else {
                    sessionStorage.setItem('ednytatto_pending_scan', code);
                    window.location.href = '/sales/pos/';
                }
            }
            return;
        }

        if (e.key.length === 1) {
            if (now - scanLastAt > 80) scanBuffer = '';
            scanBuffer += e.key;
            scanLastAt = now;
            const tag = e.target ? e.target.tagName : '';
            if (scanBuffer.length >= 4 && (tag === 'INPUT' || tag === 'TEXTAREA')) {
                e.preventDefault();
            }
        }
    });
})();
