/**
 * DealCircuit Frontend Application Engine
 * ShopEase Design System Adaptation — High-Speed, Responsive, Live Sync
 */

(function () {
  'use strict';

  // Safe Storage Helpers (prevent throws in Safari private mode or if storage disabled)
  function safeGetStorage(key, fallback) {
    try {
      const val = localStorage.getItem(key);
      return val !== null ? val : fallback;
    } catch (e) {
      return fallback;
    }
  }

  function safeSetStorage(key, value) {
    try {
      localStorage.setItem(key, value);
    } catch (e) {
      // Storage unavailable or quota exceeded
    }
  }

  // State Management
  const FALLBACK_IMG = "data:image/svg+xml;utf8,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 400 400' fill='none'><rect width='400' height='400' fill='%23F1F5F9'/><circle cx='200' cy='180' r='50' fill='%23E2E8F0'/><text x='200' y='270' text-anchor='middle' fill='%2364748B' font-family='sans-serif' font-size='14' font-weight='700'>DealCircuit Verified Deal</text></svg>";
  let allDeals = [];
  let allCoupons = [];
  let currentView = 'deals'; // 'deals' | 'coupons' | 'loot' | 'under499' | 'wishlist'
  let currentCategory = 'all';
  let currentStore = 'all'; // 'all' | 'amazon' | 'flipkart' | 'myntra' | 'ajio'
  let searchQuery = '';
  let sortBy = 'newest';
  let hideExpired = false;
  let wishlist = [];
  try {
    const rawWishlist = safeGetStorage('dc_wishlist', '[]');
    wishlist = JSON.parse(rawWishlist);
    if (!Array.isArray(wishlist)) wishlist = [];
  } catch (e) {
    wishlist = [];
  }

  // DOM Elements
  const dealsGrid = document.getElementById('deals-grid');
  const emptyState = document.getElementById('empty-state');
  const searchInput = document.getElementById('deal-search');
  const searchClear = document.getElementById('search-clear');
  const sortSelect = document.getElementById('sort-select');
  const chkHideExpired = document.getElementById('chk-hide-expired');
  const visibleCount = document.getElementById('visible-count');
  const tabDealsCount = document.getElementById('tab-deals-count');
  const countCoupons = document.getElementById('count-coupons');
  const wishlistCount = document.getElementById('wishlist-count');
  const themeToggle = document.getElementById('theme-toggle');
  const toast = document.getElementById('toast');
  const toastMsg = document.getElementById('toast-message');
  const btnReset = document.getElementById('btn-reset-filters');
  const btnWishlist = document.getElementById('btn-wishlist');
  const adStickyMobile = document.getElementById('ad-sticky-mobile');
  const adStickyClose = document.getElementById('ad-sticky-close');

  // Initialize
  document.addEventListener('DOMContentLoaded', init);

  async function init() {
    setupTheme();
    setupEventListeners();
    updateWishlistBadge();
    initStickyAd();
    await loadData();
    handleUrlParams();
    render();
    triggerAdSense();
  }

  // 1. Theme Management (Light by Default, Dark Optional)
  function setupTheme() {
    const savedTheme = safeGetStorage('dc_theme', 'light');
    document.documentElement.setAttribute('data-theme', savedTheme);
    updateThemeIcon(savedTheme);

    if (themeToggle) {
      themeToggle.addEventListener('click', () => {
        const current = document.documentElement.getAttribute('data-theme');
        const next = current === 'dark' ? 'light' : 'dark';
        document.documentElement.setAttribute('data-theme', next);
        safeSetStorage('dc_theme', next);
        updateThemeIcon(next);
      });
    }
  }

  function updateThemeIcon(theme) {
    if (!themeToggle) return;
    const icon = themeToggle.querySelector('.theme-icon');
    if (icon) icon.textContent = theme === 'light' ? '🌙' : '☀️';
  }

  // Sticky Mobile Ad initialization
  function initStickyAd() {
    if (!adStickyMobile || !adStickyClose) return;
    if (safeGetStorage('dc_sticky_ad_dismissed', 'false') === 'true') {
      adStickyMobile.style.display = 'none';
      return;
    }
    adStickyClose.addEventListener('click', () => {
      adStickyMobile.style.display = 'none';
      safeSetStorage('dc_sticky_ad_dismissed', 'true');
    });
  }

  // 2. Load Deals & Coupons from API / JSON
  async function loadData() {
    try {
      const res = await fetch('data/deals.json?t=' + Date.now());
      if (!res.ok) throw new Error('Failed to load deals.json');
      const data = await res.json();
      allDeals = Array.isArray(data.deals) ? data.deals : [];
      allCoupons = Array.isArray(data.coupons) ? data.coupons : [];

      // Update Header Counters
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
    // Search Input with Debounced Live Filter
    let searchDebounce = null;
    if (searchInput) {
      searchInput.addEventListener('input', (e) => {
        clearTimeout(searchDebounce);
        searchDebounce = setTimeout(() => {
          searchQuery = (e.target.value || '').trim().toLowerCase();
          if (searchClear) searchClear.style.display = searchQuery ? 'block' : 'none';
          render();
        }, 200);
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

        const recSection = document.getElementById('recommended');
        if (recSection) {
          recSection.scrollIntoView({ behavior: 'smooth' });
        }
      });
    });

    // Multi-Store Filter Pills
    document.querySelectorAll('.store-pill').forEach((pill) => {
      pill.addEventListener('click', () => {
        document.querySelectorAll('.store-pill').forEach((p) => p.classList.remove('active'));
        pill.classList.add('active');
        currentStore = pill.getAttribute('data-store') || 'all';
        render();
      });
    });

    // View Tabs (Deals vs Coupons vs Loot vs Under 499)
    document.querySelectorAll('.view-tab').forEach((tab) => {
      tab.addEventListener('click', () => {
        const target = tab.getAttribute('data-view');
        updateViewTabsUI(target);
        currentView = target;
        render();
      });
    });

    // Subnav Links Filtering & Smooth Scrolling
    document.querySelectorAll('.subnav-link').forEach((link) => {
      link.addEventListener('click', (e) => {
        const cat = link.getAttribute('data-filter');
        const viewTarget = link.getAttribute('data-view-target');
        const href = link.getAttribute('href') || '';

        document.querySelectorAll('.subnav-link').forEach((l) => l.classList.remove('active'));
        link.classList.add('active');

        if (viewTarget) {
          e.preventDefault();
          currentView = viewTarget;
          updateViewTabsUI(viewTarget);
          render();
          const recSection = document.getElementById('recommended');
          if (recSection) recSection.scrollIntoView({ behavior: 'smooth' });
        } else if (cat) {
          currentCategory = cat;
          currentView = 'deals';
          updateViewTabsUI('deals');
          syncCategoryCardsUI(cat);
          render();
        } else if (href.startsWith('#')) {
          e.preventDefault();
          const targetEl = document.querySelector(href);
          if (targetEl) targetEl.scrollIntoView({ behavior: 'smooth' });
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
        currentStore = 'all';
        currentView = 'deals';
        document.querySelectorAll('.store-pill').forEach((p) => {
          p.classList.toggle('active', p.getAttribute('data-store') === 'all');
        });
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

    // Footer Category Links
    document.querySelectorAll('.footer-list a[data-category]').forEach((link) => {
      link.addEventListener('click', (e) => {
        e.preventDefault();
        const cat = link.getAttribute('data-category');
        if (cat) {
          currentCategory = cat;
          currentView = 'deals';
          updateViewTabsUI('deals');
          syncCategoryCardsUI(cat);
          render();
          const recSection = document.getElementById('recommended');
          if (recSection) recSection.scrollIntoView({ behavior: 'smooth' });
        }
      });
    });
  }

  function handleUrlParams() {
    try {
      const params = new URLSearchParams(window.location.search);
      const cat = params.get('category');
      const store = params.get('store');
      const q = params.get('q');
      const hash = window.location.hash;

      if (cat) {
        currentCategory = cat;
        syncCategoryCardsUI(cat);
      }
      if (store) {
        currentStore = store.toLowerCase();
        document.querySelectorAll('.store-pill').forEach((pill) => {
          pill.classList.toggle('active', pill.getAttribute('data-store') === currentStore);
        });
      }
      if (q) {
        searchQuery = q.toLowerCase();
        if (searchInput) searchInput.value = q;
        if (searchClear) searchClear.style.display = 'block';
      }
      if (hash === '#coupons' || hash === '#coupons-section') {
        currentView = 'coupons';
        updateViewTabsUI('coupons');
      } else if (hash === '#wishlist' || hash === '#saved') {
        currentView = 'wishlist';
        updateViewTabsUI('wishlist');
      }
    } catch (e) {
      // ignore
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
        if (!c) return false;

        // Store Filter for Coupons
        if (currentStore !== 'all') {
          const s = (c.store || '').toLowerCase();
          const u = (c.url || '').toLowerCase();
          if (currentStore === 'amazon' && !s.includes('amazon') && !u.includes('amazon.in')) return false;
          if (currentStore === 'flipkart' && !s.includes('flipkart') && !u.includes('fktr.in') && !u.includes('flipkart.com')) return false;
          if (currentStore === 'myntra' && !s.includes('myntra') && !u.includes('myntr.it') && !u.includes('myntra.com')) return false;
          if (currentStore === 'ajio' && !s.includes('ajio') && !u.includes('ajiio.in') && !u.includes('ajio.com')) return false;
        }

        const matchesCategory = currentCategory === 'all' || c.category === currentCategory;
        const titleStr = (c.title || '').toLowerCase();
        const codeStr = (c.code || '').toLowerCase();
        const descStr = (c.description || '').toLowerCase();
        const storeStr = (c.store || '').toLowerCase();

        const matchesSearch =
          !searchQuery ||
          titleStr.includes(searchQuery) ||
          codeStr.includes(searchQuery) ||
          descStr.includes(searchQuery) ||
          storeStr.includes(searchQuery);

        return matchesCategory && matchesSearch;
      });
      return { type: 'coupons', items: filtered };
    }

    // Deals Filtering
    let filtered = allDeals.filter((d) => {
      if (!d) return false;

      // Store Filter
      if (currentStore !== 'all') {
        const s = (d.store || '').toLowerCase();
        const u = (d.url || '').toLowerCase();
        if (currentStore === 'amazon' && !s.includes('amazon') && !u.includes('amazon.in')) return false;
        if (currentStore === 'flipkart' && !s.includes('flipkart') && !u.includes('fktr.in') && !u.includes('flipkart.com')) return false;
        if (currentStore === 'myntra' && !s.includes('myntra') && !u.includes('myntr.it') && !u.includes('myntra.com')) return false;
        if (currentStore === 'ajio' && !s.includes('ajio') && !u.includes('ajiio.in') && !u.includes('ajio.com')) return false;
      }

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
      const titleStr = (d.title || '').toLowerCase();
      const asinStr = String(d.asin || '').toLowerCase();
      const catStr = (d.category || '').toLowerCase();
      const storeStr = (d.store || '').toLowerCase();
      const featuresStr = Array.isArray(d.features) ? d.features.join(' ').toLowerCase() : '';

      const matchesSearch =
        !searchQuery ||
        titleStr.includes(searchQuery) ||
        asinStr.includes(searchQuery) ||
        catStr.includes(searchQuery) ||
        storeStr.includes(searchQuery) ||
        featuresStr.includes(searchQuery);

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

      if (sortBy === 'newest') {
        const timeA = new Date(a.posted_at || 0).getTime();
        const timeB = new Date(b.posted_at || 0).getTime();
        return timeB - timeA;
      }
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
      items.forEach((d, idx) => {
        html += renderDealCard(d);
        // Inject an In-Feed Native Ad Card every 6 deals
        if ((idx + 1) % 6 === 0 && idx < items.length - 1) {
          html += renderInFeedAdCard(Math.floor((idx + 1) / 6));
        }
      });
    }

    dealsGrid.innerHTML = html;
    attachCardActionHandlers();
    triggerAdSense();
  }

  // 5.5 In-Feed Native Ad Card
  function renderInFeedAdCard(adIndex) {
    return `
      <article class="deal-card ad-card-infeed" aria-label="Sponsored Partner Offer">
        <div class="ad-card-badge">SPONSORED</div>
        <div class="ad-card-slot">
          <ins class="adsbygoogle"
               style="display:block"
               data-ad-client="ca-pub-2204884170150520"
               data-ad-slot="3456789012"
               data-ad-format="fluid"
               data-ad-layout-key="-fb+5w+4e-db+86"
               data-full-width-responsive="true"></ins>
        </div>
        <div class="ad-card-native-content">
          <div class="ad-native-icon">⚡</div>
          <span class="ad-native-badge">VIP DEAL RADAR</span>
          <h4 class="ad-native-title">Never Miss 80% Off Glitch Deals</h4>
          <p class="ad-native-desc">Join 10,000+ smart Indian shoppers receiving instant loot alerts & promo codes on Telegram.</p>
          <a href="https://t.me/DealCircuitDaily" target="_blank" rel="noopener noreferrer" class="btn-grab btn-ad-native" aria-label="Join DealCircuit VIP Telegram">
            Join VIP Telegram 📱
          </a>
        </div>
      </article>
    `;
  }

  // 6. Template: Deal Card (ShopEase Design with Expiry & Multi-Store Handling)
  function renderDealCard(deal) {
    const isExpired = Boolean(deal.expired);
    const safeTitle = escapeHtml(deal.title || 'Special Deal');
    const category = deal.category_label || 'Flash Deal';
    const isSaved = wishlist.includes(deal.asin);
    const ratingHtml = deal.rating
      ? `<div class="card-rating"><span>★★★★★</span> <span class="rating-score">(${deal.rating})</span></div>`
      : `<div class="card-rating card-verified-tag"><span class="badge-dot" style="color: #10B981;">⚡</span> <span class="rating-score" style="color: #059669; font-weight: 700;">Verified Price Drop</span></div>`;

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
      `🔥 *HOT ${storeName.toUpperCase()} DEAL (${deal.discount || 'Deal'}):* ${deal.title}\n` +
      `💰 *Price:* ${deal.deal_price}\n` +
      `🛒 *Buy on ${storeName}:* ${deal.url}\n\n` +
      `⚡ *Browse live loot drops:* https://dealcircuit.in`
    );
    const waUrl = `https://api.whatsapp.com/send?text=${waText}`;

    const discountBadge = isExpired
      ? `<span class="card-discount-tag" style="background: #64748B;">⏰ EXPIRED</span>`
      : `<span class="card-discount-tag">${deal.discount || 'FLASH DEAL'}</span>`;

    const ctaButton = isExpired
      ? `<a href="https://t.me/DealCircuitDaily" target="_blank" rel="noopener noreferrer" class="btn-grab btn-expired" title="Deal expired. Join Telegram for next drop" aria-label="Deal expired. Join Telegram for next drop">
           Missed it? Join Telegram 🔔
         </a>`
      : `<a href="${deal.url}" target="_blank" rel="noopener noreferrer" class="btn-grab btn-store-${storeSlug}" aria-label="Buy ${safeTitle} on ${storeName}">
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
          <button class="btn-wishlist ${isSaved ? 'active' : ''}" data-asin="${deal.asin}" title="${isSaved ? 'Remove from Saved' : 'Save Deal'}" aria-label="${isSaved ? 'Remove from Saved' : 'Save Deal'}">
            ${isSaved ? '❤️' : '♡'}
          </button>
          <img src="${deal.image || FALLBACK_IMG}" alt="${safeTitle}" class="card-img" loading="lazy" onerror="this.onerror=null; this.src='${FALLBACK_IMG}';">
        </div>
        <div class="card-content">
          <div class="card-meta-row">
            <span class="card-category">${category}</span>
          </div>
          <h3 class="card-title" title="${safeTitle}">${safeTitle}</h3>
          
          ${ratingHtml}

          <div class="card-price-row">
            <span class="deal-price">${deal.deal_price}</span>
            ${deal.original_price ? `<span class="mrp-price">${deal.original_price}</span>` : ''}
          </div>

          ${expiredNote}

          <div class="card-actions">
            ${ctaButton}
            <a href="${waUrl}" target="_blank" rel="noopener noreferrer" class="btn-share-wa" title="Share on WhatsApp" aria-label="Share deal on WhatsApp">
              💬
            </a>
          </div>
        </div>
      </article>
    `;
  }

  // 7. Template: Coupon Card
  function renderCouponCard(coupon) {
    const safeTitle = escapeHtml(coupon.title || 'Verified Coupon');
    const safeDesc = escapeHtml(coupon.description || '');
    let storeName = coupon.store || 'Amazon';
    if (storeName === 'Amazon India' || storeName === 'Amazon Fresh') storeName = 'Amazon';
    const storeSlug = storeName.toLowerCase().replace(/[^a-z]/g, '');

    return `
      <article class="coupon-card" data-id="${coupon.id}">
        <div style="display:flex;align-items:center;justify-content:space-between;margin-bottom:10px;">
          <span class="coupon-badge" style="margin-bottom:0;">${coupon.discount || 'PROMO'}</span>
          <span class="store-badge-float store-badge-${storeSlug}" style="position:static;">${storeName}</span>
        </div>
        <h3 class="coupon-title">${safeTitle}</h3>
        <p class="coupon-desc">${safeDesc}</p>
        
        <div class="coupon-code-box">
          <span class="coupon-code">${coupon.code}</span>
          <button class="btn-copy-code" data-code="${coupon.code}" data-url="${coupon.url}" aria-label="Copy coupon code ${coupon.code}">
            Copy Code
          </button>
        </div>

        <div class="card-actions">
          <a href="${coupon.url}" target="_blank" rel="noopener noreferrer" class="btn-grab btn-store-${storeSlug} btn-copy-and-open" data-code="${coupon.code}" data-url="${coupon.url}" aria-label="Apply coupon code ${coupon.code} on ${storeName}">
            Apply on ${storeName} ➔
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
        if (asin) toggleWishlist(asin, btn);
      });
    });

    // Copy Coupon Code
    document.querySelectorAll('.btn-copy-code, .btn-copy-and-open').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        const code = btn.getAttribute('data-code');
        if (code) {
          copyToClipboard(code);
          showToast(`Coupon code "${code}" copied! Applying at checkout...`);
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
      btn.setAttribute('aria-label', 'Save Deal');
      showToast('Removed from Saved Deals');
    } else {
      wishlist.push(asin);
      btn.classList.add('active');
      btn.textContent = '❤️';
      btn.setAttribute('aria-label', 'Remove from Saved');
      showToast('Added to Saved Deals! ❤️');
    }
    safeSetStorage('dc_wishlist', JSON.stringify(wishlist));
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
    try {
      document.execCommand('copy');
    } catch (err) {
      console.warn('Fallback copy failed', err);
    }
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

  // AdSense Push Helper
  function triggerAdSense() {
    try {
      const ads = document.querySelectorAll('.adsbygoogle:not([data-adsbygoogle-status])');
      ads.forEach(() => {
        try {
          (window.adsbygoogle = window.adsbygoogle || []).push({});
        } catch (e) {
          // ignore duplicate push or blocked errors
        }
      });
    } catch (e) {
      // ignore
    }
  }

  // Utility: HTML Escaping
  function escapeHtml(str) {
    if (!str) return '';
    return String(str)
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
        store: 'Amazon India',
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
        asin: 'FL_1794217867',
        title: 'boAt Airdopes 131 Wireless Earbuds (60H Playtime)',
        category: 'audio',
        category_label: 'Audio & Sound',
        store: 'Flipkart',
        deal_price: '₹899',
        deal_price_num: 899,
        original_price: '₹2,990',
        discount: '70% OFF',
        discount_num: 70,
        image: 'https://www.boat-lifestyle.com/cdn/shop/products/c2386af9-4349-432f-8ba5-2b6aa06025c8_600x.png',
        url: 'https://fktr.in/68IC56a',
        hotness: 95
      },
      {
        asin: 'B08LPB2958',
        title: 'Cadbury Dairy Milk Chocolate Multipack',
        category: 'grocery',
        category_label: 'Groceries & Sweets',
        store: 'Amazon India',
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
        store: 'Amazon India',
        category: 'kitchen',
        url: 'https://amazon.in/dp/B09W2N3X9L?tag=dealcircuit08-21'
      },
      {
        id: 'c2',
        code: 'BEAUTY20',
        title: 'Extra 20% Off on Lakme & Biotique Skincare',
        description: 'Get additional 20% off on premium serums, moisturisers, and bodywash combos.',
        discount: '20% OFF',
        store: 'Amazon India',
        category: 'beauty',
        url: 'https://amazon.in/dp/B08M4QF7V9?tag=dealcircuit08-21'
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
