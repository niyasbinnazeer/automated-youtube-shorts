/**
 * DealCircuit Frontend Application Engine
 * ShopEase Design System Adaptation — High-Speed, Responsive, Live Sync
 */

(function () {
  'use strict';

  // State Management
  let allDeals = [];
  let allCoupons = [];
  let currentView = 'deals'; // 'deals' | 'coupons' | 'loot' | 'under499'
  let currentCategory = 'all';
  let searchQuery = '';
  let sortBy = 'discount-desc';
  let hideExpired = false;
  let wishlist = JSON.parse(localStorage.getItem('dc_wishlist') || '[]');

  // DOM Elements
  const dealsGrid = document.getElementById('deals-grid');
  const emptyState = document.getElementById('empty-state');
  const searchInput = document.getElementById('deal-search');
  const searchClear = document.getElementById('search-clear');
  const sortSelect = document.getElementById('sort-select');
  const chkHideExpired = document.getElementById('chk-hide-expired');
  const visibleCount = document.getElementById('visible-count');
  const countDeals = document.getElementById('count-deals');
  const tabDealsCount = document.getElementById('tab-deals-count');
  const countCoupons = document.getElementById('count-coupons');
  const wishlistCount = document.getElementById('wishlist-count');
  const themeToggle = document.getElementById('theme-toggle');
  const toast = document.getElementById('toast');
  const toastMsg = document.getElementById('toast-message');
  const btnReset = document.getElementById('btn-reset-filters');
  const btnWishlist = document.getElementById('btn-wishlist');

  // Initialize
  document.addEventListener('DOMContentLoaded', init);

  async function init() {
    setupTheme();
    setupEventListeners();
    updateWishlistBadge();
    await loadData();
  }

  // 1. Theme Management (Light by Default, Dark Optional)
  function setupTheme() {
    const savedTheme = localStorage.getItem('dc_theme') || 'light';
    document.documentElement.setAttribute('data-theme', savedTheme);
    updateThemeIcon(savedTheme);

    if (themeToggle) {
      themeToggle.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme');
        const next = current === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', next);
        localStorage.setItem('dc_theme', next);
        updateThemeIcon(next);
      });
    }
  }

  function updateThemeIcon(theme) {
    if (!themeToggle) return;
    const icon = themeToggle.querySelector('.theme-icon');
    if (icon) icon.textContent = theme === 'light' ? '🌙' : '☀️';
  }

  // 2. Load Deals & Coupons from API / JSON
  async function loadData() {
    try {
      const res = await fetch('data/deals.json?t=' + Date.now());
      if (!res.ok) throw new Error('Failed to load deals.json');
      const data = await res.json();
      allDeals = data.deals || [];
      allCoupons = data.coupons || [];

      // Update Header Counters
      if (countDeals) countDeals.textContent = allDeals.length;
      if (tabDealsCount) tabDealsCount.textContent = allDeals.length;
      if (countCoupons) countCoupons.textContent = allCoupons.length;
    } catch (e) {
      console.warn('Could not load data/deals.json, using fallback:', e);
      allDeals = getFallbackDeals();
      allCoupons = getFallbackCoupons();
    }
    render();
  }

  // 3. Event Listeners
  function setupEventListeners() {
    // Search Input with Debounce
    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        searchQuery = e.target.value.trim().toLowerCase();
        if (searchClear) searchClear.style.display = searchQuery ? 'block' : 'none';
        render();
      });
    }

    if (searchClear) {
      searchClear.addEventListener('click', () => {
        if (searchInput) {
          searchInput.value = '';
          searchInput.focus();
        }
        searchQuery = '';
        searchClear.style.display = 'none';
        render();
      });
    }

    // Keyboard shortcut: '/' to focus search
    window.addEventListener('keydown', (e) => {
      if (e.key === '/' && document.activeElement !== searchInput) {
        e.preventDefault();
        if (searchInput) searchInput.focus();
      }
    });

    // Circular Category Pills
    document.querySelectorAll('.category-card').forEach((card) => {
      card.addEventListener('click', () => {
        const targetView = card.getAttribute('data-view-target');
        const targetCat = card.getAttribute('data-category');

        document.querySelectorAll('.category-card').forEach((c) => c.classList.remove('active'));
        card.classList.add('active');

        if (targetView) {
          currentView = targetView;
          currentCategory = 'all';
          updateViewTabsUI(targetView);
        } else if (targetCat) {
          currentCategory = targetCat;
          currentView = 'deals';
          updateViewTabsUI('deals');
        }

        render();

        // Smooth scroll to recommended deals
        const recSection = document.getElementById('recommended');
        if (recSection) {
          recSection.scrollIntoView({ behavior: 'smooth' });
        }
      });
    });

    // View Tabs (Deals vs Coupons vs Loot vs Under 499)
    document.querySelectorAll('.view-tab').forEach((tab) => {
      tab.addEventListener('click', () => {
        updateViewTabsUI(tab.getAttribute('data-view'));
        currentView = tab.getAttribute('data-view');
        render();
      });
    });

    // Subnav Links Filtering
    document.querySelectorAll('.subnav-link').forEach((link) => {
      link.addEventListener('click', (e) => {
        const cat = link.getAttribute('data-filter');
        const viewTarget = link.getAttribute('data-view-target');

        document.querySelectorAll('.subnav-link').forEach((l) => l.classList.remove('active'));
        link.classList.add('active');

        if (viewTarget) {
          currentView = viewTarget;
          updateViewTabsUI(viewTarget);
          render();
        } else if (cat) {
          currentCategory = cat;
          currentView = 'deals';
          updateViewTabsUI('deals');
          syncCategoryCardsUI(cat);
          render();
        }
      });
    });

    // Sort Dropdown
    if (sortSelect) {
      sortSelect.addEventListener('change', (e) => {
        sortBy = e.target.value;
        render();
      });
    }

    // Hide Expired Deals Toggle
    if (chkHideExpired) {
      chkHideExpired.addEventListener('change', (e) => {
        hideExpired = e.target.checked;
        render();
      });
    }

    // Reset Filters
    if (btnReset) {
      btnReset.addEventListener('click', () => {
        if (searchInput) searchInput.value = '';
        searchQuery = '';
        if (searchClear) searchClear.style.display = 'none';
        currentCategory = 'all';
        currentView = 'deals';
        updateViewTabsUI('deals');
        syncCategoryCardsUI('all');
        render();
      });
    }

    // Wishlist Header Button Toggle
    if (btnWishlist) {
      btnWishlist.addEventListener('click', () => {
        if (currentView === 'wishlist') {
          currentView = 'deals';
          updateViewTabsUI('deals');
        } else {
          currentView = 'wishlist';
          document.querySelectorAll('.view-tab').forEach((t) => t.classList.remove('active'));
          showToast(`Showing ${wishlist.length} saved deals`);
        }
        render();
        const recSection = document.getElementById('recommended');
        if (recSection) recSection.scrollIntoView({ behavior: 'smooth' });
      });
    }
  }

  function updateViewTabsUI(viewName) {
    document.querySelectorAll('.view-tab').forEach((t) => {
      t.classList.toggle('active', t.getAttribute('data-view') === viewName);
    });
  }

  function syncCategoryCardsUI(catName) {
    document.querySelectorAll('.category-card').forEach((c) => {
      c.classList.toggle('active', c.getAttribute('data-category') === catName);
    });
  }

  // 4. Filtering and Sorting Pipeline
  function filterAndSortData() {
    if (currentView === 'coupons') {
      let filtered = allCoupons.filter((c) => {
        const matchesCategory = currentCategory === 'all' || c.category === currentCategory;
        const matchesSearch =
          !searchQuery ||
          c.title.toLowerCase().includes(searchQuery) ||
          c.code.toLowerCase().includes(searchQuery) ||
          c.description.toLowerCase().includes(searchQuery);
        return matchesCategory && matchesSearch;
      });
      return { type: 'coupons', items: filtered };
    }

    // Deals Filtering
    let filtered = allDeals.filter((d) => {
      // Category filter
      const matchesCategory = currentCategory === 'all' || d.category === currentCategory;

      // View Filter
      let matchesView = true;
      if (currentView === 'loot') {
        matchesView = (d.discount_num || 0) >= 60;
      } else if (currentView === 'under499') {
        matchesView = (d.deal_price_num || 999) <= 499;
      } else if (currentView === 'wishlist') {
        matchesView = wishlist.includes(d.asin);
      }

      // Search filter
      const matchesSearch =
        !searchQuery ||
        d.title.toLowerCase().includes(searchQuery) ||
        (d.features && d.features.some((f) => f.toLowerCase().includes(searchQuery))) ||
        (d.asin && d.asin.toLowerCase().includes(searchQuery));

      // Hide Expired Filter
      if (hideExpired && d.expired) {
        return false;
      }

      return matchesCategory && matchesView && matchesSearch;
    });

    // Sorting (Active deals first, Expired pushed to bottom)
    filtered.sort((a, b) => {
      const aExp = a.expired ? 1 : 0;
      const bExp = b.expired ? 1 : 0;
      if (aExp !== bExp) return aExp - bExp;

      if (sortBy === 'discount-desc') return (b.discount_num || 0) - (a.discount_num || 0);
      if (sortBy === 'price-asc') return (a.deal_price_num || 0) - (b.deal_price_num || 0);
      if (sortBy === 'price-desc') return (b.deal_price_num || 0) - (a.deal_price_num || 0);
      if (sortBy === 'hotness-desc') return (b.hotness || 0) - (a.hotness || 0);
      return 0;
    });

    return { type: 'deals', items: filtered };
  }

  // 5. Main Render Function
  function render() {
    const { type, items } = filterAndSortData();
    if (visibleCount) visibleCount.textContent = items.length;

    if (items.length === 0) {
      dealsGrid.innerHTML = '';
      if (emptyState) emptyState.style.display = 'block';
      return;
    }

    if (emptyState) emptyState.style.display = 'none';
    let html = '';

    if (type === 'coupons') {
      items.forEach((c) => {
        html += renderCouponCard(c);
      });
    } else {
      items.forEach((d) => {
        html += renderDealCard(d);
      });
    }

    dealsGrid.innerHTML = html;
    attachCardActionHandlers();
  }

  // 6. Template: Deal Card (ShopEase Design with Expiry & Multi-Store Handling)
  function renderDealCard(deal) {
    const isExpired = Boolean(deal.expired);
    const safeTitle = escapeHtml(deal.title);
    const category = deal.category_label || 'Flash Deal';
    const isSaved = wishlist.includes(deal.asin);
    const rating = (4.5 + ((parseInt(deal.asin.slice(-1), 36) || 0) % 5) * 0.1).toFixed(1);

    // Multi-Store Detection (Amazon, Flipkart, Myntra, Ajio)
    let storeName = deal.store;
    if (!storeName || storeName === 'Amazon India') {
      const u = (deal.url || '').toLowerCase();
      if (u.includes('flipkart') || u.includes('fktr.in')) storeName = 'Flipkart';
      else if (u.includes('myntra') || u.includes('myntr.it')) storeName = 'Myntra';
      else if (u.includes('ajio') || u.includes('ajiio.in')) storeName = 'Ajio';
      else storeName = 'Amazon';
    }
    const storeSlug = storeName.toLowerCase().replace(/[^a-z]/g, '');

    const waText = encodeURIComponent(
      `🔥 *HOT ${storeName.toUpperCase()} DEAL (${deal.discount}):* ${deal.title}\n` +
      `💰 *Price:* ${deal.deal_price}\n` +
      `🛒 *Buy on ${storeName}:* ${deal.url}\n\n` +
      `⚡ *Browse live loot drops:* https://dealcircuit.in`
    );
    const waUrl = `https://api.whatsapp.com/send?text=${waText}`;

    const discountBadge = isExpired
      ? `<span class="card-discount-tag" style="background: #64748B;">⏰ EXPIRED</span>`
      : `<span class="card-discount-tag">${deal.discount}</span>`;

    const ctaButton = isExpired
      ? `<a href="https://t.me/DealCircuitDaily" target="_blank" rel="noopener noreferrer" class="btn-grab btn-expired" title="Deal expired. Join Telegram for next drop">
           Missed it? Join Telegram 🔔
         </a>`
      : `<a href="${deal.url}" target="_blank" rel="noopener noreferrer" class="btn-grab btn-store-${storeSlug}">
           Buy on ${storeName}
           <svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2.5"><path d="M6 2L3 6v14a2 2 0 0 0 2 2h14a2 2 0 0 0 2-2V6l-3-4z"></path><line x1="3" y1="6" x2="21" y2="6"></line></svg>
         </a>`;

    const expiredNote = isExpired
      ? `<div class="card-expired-note">⚠️ Price restored or out of stock on ${storeName}</div>`
      : '';

    return `
      <article class="deal-card ${isExpired ? 'expired-deal' : ''}" data-asin="${deal.asin}">
        <div class="card-img-wrap">
          ${discountBadge}
          <span class="store-badge-float store-badge-${storeSlug}">${storeName}</span>
          <button class="btn-wishlist ${isSaved ? 'active' : ''}" data-asin="${deal.asin}" title="${isSaved ? 'Remove from Saved' : 'Save Deal'}">
            ${isSaved ? '❤️' : '♡'}
          </button>
          <img src="${deal.image}" alt="${safeTitle}" class="card-img" loading="lazy" onerror="this.onerror=null; this.src='https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg';">
        </div>
        <div class="card-content">
          <div class="card-meta-row">
            <span class="card-category">${category}</span>
          </div>
          <h3 class="card-title" title="${safeTitle}">${safeTitle}</h3>
          
          <div class="card-rating">
            <span>★★★★★</span>
            <span class="rating-score">(${rating})</span>
          </div>

          <div class="card-price-row">
            <span class="deal-price">${deal.deal_price}</span>
            ${deal.original_price ? `<span class="mrp-price">${deal.original_price}</span>` : ''}
          </div>

          ${expiredNote}

          <div class="card-actions">
            ${ctaButton}
            <a href="${waUrl}" target="_blank" rel="noopener noreferrer" class="btn-share-wa" title="Share on WhatsApp">
              💬
            </a>
          </div>
        </div>
      </article>
    `;
  }

  // 7. Template: Coupon Card
  function renderCouponCard(coupon) {
    const safeTitle = escapeHtml(coupon.title);
    const safeDesc = escapeHtml(coupon.description);

    return `
      <article class="coupon-card" data-id="${coupon.id}">
        <span class="coupon-badge">${coupon.discount}</span>
        <h3 class="coupon-title">${safeTitle}</h3>
        <p class="coupon-desc">${safeDesc}</p>
        
        <div class="coupon-code-box">
          <span class="coupon-code">${coupon.code}</span>
          <button class="btn-copy-code" data-code="${coupon.code}" data-url="${coupon.url}">
            Copy Code
          </button>
        </div>

        <div class="card-actions">
          <a href="${coupon.url}" target="_blank" rel="noopener noreferrer" class="btn-grab btn-copy-and-open" data-code="${coupon.code}" data-url="${coupon.url}">
            Apply on Amazon ➔
          </a>
        </div>
      </article>
    `;
  }

  // 8. Event Delegation for Cards (Wishlist + Coupon Copy)
  function attachCardActionHandlers() {
    // Wishlist Toggles
    document.querySelectorAll('.btn-wishlist').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        e.stopPropagation();
        const asin = btn.getAttribute('data-asin');
        toggleWishlist(asin, btn);
      });
    });

    // Copy Coupon Code
    document.querySelectorAll('.btn-copy-code, .btn-copy-and-open').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        const code = btn.getAttribute('data-code');
        const url = btn.getAttribute('data-url');
        if (code) {
          copyToClipboard(code);
          showToast(`Coupon code "${code}" copied! Opening Amazon...`);
          if (btn.classList.contains('btn-copy-and-open') && url) {
            setTimeout(() => {
              window.open(url, '_blank');
            }, 600);
          }
        }
      });
    });
  }

  // Wishlist Logic
  function toggleWishlist(asin, btn) {
    if (wishlist.includes(asin)) {
      wishlist = wishlist.filter((id) => id !== asin);
      btn.classList.remove('active');
      btn.textContent = '♡';
      showToast('Removed from Saved Deals');
    } else {
      wishlist.push(asin);
      btn.classList.add('active');
      btn.textContent = '❤️';
      showToast('Added to Saved Deals! ❤️');
    }
    localStorage.setItem('dc_wishlist', JSON.stringify(wishlist));
    updateWishlistBadge();
    if (currentView === 'wishlist') render();
  }

  function updateWishlistBadge() {
    if (wishlistCount) wishlistCount.textContent = wishlist.length;
  }

  // Copy to Clipboard Helper
  function copyToClipboard(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).catch(() => fallbackCopy(text));
    } else {
      fallbackCopy(text);
    }
  }

  function fallbackCopy(text) {
    const input = document.createElement('textarea');
    input.value = text;
    document.body.appendChild(input);
    input.select();
    document.execCommand('copy');
    document.body.removeChild(input);
  }

  // Toast Notification
  let toastTimer = null;
  function showToast(message) {
    if (!toast || !toastMsg) return;
    toastMsg.textContent = message;
    toast.classList.add('show');
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => {
      toast.classList.remove('show');
    }, 2800);
  }

  // Utility: HTML Escaping
  function escapeHtml(str) {
    if (!str) return '';
    return str
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#039;');
  }

  // Fallbacks in case deals.json is temporarily unreachable
  function getFallbackDeals() {
    return [
      {
        asin: 'B0F7Y54PJX',
        title: 'boAt Rockerz 113 Wireless Neckband, 40H Playtime',
        category: 'audio',
        category_label: 'Audio & Sound',
        deal_price: '₹699',
        deal_price_num: 699,
        original_price: '₹2,490',
        discount: '72% OFF',
        discount_num: 72,
        image: 'https://m.media-amazon.com/images/I/41YX5pqCzNL.jpg',
        url: 'https://amazon.in/dp/B0F7Y54PJX?tag=dealcircuit08-21',
        hotness: 98
      },
      {
        asin: 'B08LPB2958',
        title: 'Cadbury Dairy Milk Chocolate Multipack',
        category: 'grocery',
        category_label: 'Groceries & Sweets',
        deal_price: '₹20',
        deal_price_num: 20,
        original_price: '₹90',
        discount: '78% OFF',
        discount_num: 78,
        image: 'https://m.media-amazon.com/images/I/41rir03E+dL.jpg',
        url: 'https://amazon.in/dp/B08LPB2958?tag=dealcircuit08-21',
        hotness: 99
      }
    ];
  }

  function getFallbackCoupons() {
    return [
      {
        id: 'c1',
        code: 'IFB1000',
        title: 'Flat ₹1,000 Off on IFB Inverter Refrigerators',
        description: 'Apply coupon code at checkout for extra ₹1,000 instant discount on 4-Star & 5-Star models.',
        discount: '₹1,000 OFF',
        url: 'https://amazon.in/dp/B04EPNWNV?tag=dealcircuit08-21'
      }
    ];
  }

  // ========================================================
  // LEGAL & POLICY MODAL LOGIC (AdSense & Amazon Compliance)
  // ========================================================
  const legalModal = document.getElementById('legal-modal');
  const btnCloseModal = document.getElementById('btn-close-modal');
  const btnModalDone = document.getElementById('btn-modal-done');
  const legalTabBtns = document.querySelectorAll('.legal-tab-btn');
  const legalTabContents = document.querySelectorAll('.legal-tab-content');
  const legalTriggers = document.querySelectorAll('.legal-trigger');

  function openLegalModal(policyKey) {
    if (!legalModal) return;
    switchLegalTab(policyKey || 'privacy');
    legalModal.classList.add('open');
    legalModal.setAttribute('aria-hidden', 'false');
    document.body.style.overflow = 'hidden';
  }

  function closeLegalModal() {
    if (!legalModal) return;
    legalModal.classList.remove('open');
    legalModal.setAttribute('aria-hidden', 'true');
    document.body.style.overflow = '';
  }

  function switchLegalTab(tabId) {
    legalTabBtns.forEach(btn => {
      btn.classList.toggle('active', btn.dataset.tab === tabId);
    });
    legalTabContents.forEach(content => {
      content.classList.toggle('active', content.id === `tab-${tabId}`);
    });
  }

  legalTriggers.forEach(trigger => {
    trigger.addEventListener('click', (e) => {
      e.preventDefault();
      const policy = trigger.dataset.policy;
      openLegalModal(policy);
    });
  });

  legalTabBtns.forEach(btn => {
    btn.addEventListener('click', () => {
      switchLegalTab(btn.dataset.tab);
    });
  });

  if (btnCloseModal) btnCloseModal.addEventListener('click', closeLegalModal);
  if (btnModalDone) btnModalDone.addEventListener('click', closeLegalModal);

  if (legalModal) {
    legalModal.addEventListener('click', (e) => {
      if (e.target === legalModal) closeLegalModal();
    });
  }

  document.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && legalModal && legalModal.classList.contains('open')) {
      closeLegalModal();
    }
  });

})();
