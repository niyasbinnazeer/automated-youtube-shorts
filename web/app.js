/**
 * DealCircuit Frontend Application Engine
 * High-speed, responsive, AdSense-ready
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

  // DOM Elements
  const dealsGrid = document.getElementById('deals-grid');
  const emptyState = document.getElementById('empty-state');
  const searchInput = document.getElementById('deal-search');
  const searchClear = document.getElementById('search-clear');
  const sortSelect = document.getElementById('sort-select');
  const visibleCount = document.getElementById('visible-count');
  const toolbarInfo = document.getElementById('toolbar-info');
  const countDeals = document.getElementById('count-deals');
  const countCoupons = document.getElementById('count-coupons');
  const statDeals = document.getElementById('stat-deals');
  const statDiscount = document.getElementById('stat-discount');
  const statCoupons = document.getElementById('stat-coupons');
  const themeToggle = document.getElementById('theme-toggle');
  const toast = document.getElementById('toast');
  const toastMsg = document.getElementById('toast-message');
  const btnReset = document.getElementById('btn-reset-filters');

  // Initialize
  document.addEventListener('DOMContentLoaded', init);

  async function init() {
    setupTheme();
    setupEventListeners();
    await loadData();
  }

  // 1. Theme Management (Light by Default, Dark Optional)
  function setupTheme() {
    const savedTheme = localStorage.getItem('dc_theme') || 'light';
    document.documentElement.setAttribute('data-theme', savedTheme);
    updateThemeIcon(savedTheme);

    themeToggle.addEventListener('click', () => {
      const current = document.documentElement.getAttribute('data-theme');
      const next = current === 'dark' ? 'light' : 'dark';
      document.documentElement.setAttribute('data-theme', next);
      localStorage.setItem('dc_theme', next);
      updateThemeIcon(next);
    });
  }

  function updateThemeIcon(theme) {
    themeToggle.querySelector('.theme-icon').textContent = theme === 'light' ? '🌙' : '☀️';
  }

  // 2. Load Deals & Coupons from API / JSON
  async function loadData() {
    try {
      const res = await fetch('data/deals.json');
      if (!res.ok) throw new Error('Failed to load deals.json');
      const data = await res.json();
      allDeals = data.deals || [];
      allCoupons = data.coupons || [];

      // Update Header Stats
      countDeals.textContent = allDeals.length;
      countCoupons.textContent = allCoupons.length;
      if (statDeals) statDeals.textContent = allDeals.length;
      if (statCoupons) statCoupons.textContent = allCoupons.length;
      if (data.stats && data.stats.avg_discount && statDiscount) {
        statDiscount.textContent = data.stats.avg_discount;
      }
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
    searchInput.addEventListener('input', (e) => {
      searchQuery = e.target.value.trim().toLowerCase();
      searchClear.style.display = searchQuery ? 'block' : 'none';
      render();
    });

    searchClear.addEventListener('click', () => {
      searchInput.value = '';
      searchQuery = '';
      searchClear.style.display = 'none';
      render();
      searchInput.focus();
    });

    // Keyboard shortcut: '/' to focus search
    window.addEventListener('keydown', (e) => {
      if (e.key === '/' && document.activeElement !== searchInput) {
        e.preventDefault();
        searchInput.focus();
      }
    });

    // View Tabs (Deals vs Coupons vs Loot vs Under 499)
    document.querySelectorAll('.view-tab').forEach((tab) => {
      tab.addEventListener('click', () => {
        document.querySelectorAll('.view-tab').forEach((t) => t.classList.remove('active'));
        tab.classList.add('active');
        currentView = tab.getAttribute('data-view');
        render();
      });
    });

    // Category Pills
    document.querySelectorAll('.cat-pill').forEach((pill) => {
      pill.addEventListener('click', () => {
        document.querySelectorAll('.cat-pill').forEach((p) => p.classList.remove('active'));
        pill.classList.add('active');
        currentCategory = pill.getAttribute('data-category');
        render();
      });
    });

    // Sort Dropdown
    sortSelect.addEventListener('change', (e) => {
      sortBy = e.target.value;
      render();
    });

    // Reset Filters
    if (btnReset) {
      btnReset.addEventListener('click', () => {
        searchInput.value = '';
        searchQuery = '';
        searchClear.style.display = 'none';
        currentCategory = 'all';
        currentView = 'deals';
        document.querySelectorAll('.cat-pill').forEach((p) => p.classList.toggle('active', p.getAttribute('data-category') === 'all'));
        document.querySelectorAll('.view-tab').forEach((t) => t.classList.toggle('active', t.getAttribute('data-view') === 'deals'));
        render();
      });
    }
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
        matchesView = d.discount_num >= 60;
      } else if (currentView === 'under499') {
        matchesView = d.deal_price_num <= 499;
      }

      // Search filter
      const matchesSearch =
        !searchQuery ||
        d.title.toLowerCase().includes(searchQuery) ||
        (d.features && d.features.some((f) => f.toLowerCase().includes(searchQuery))) ||
        (d.asin && d.asin.toLowerCase().includes(searchQuery));

      return matchesCategory && matchesView && matchesSearch;
    });

    // Sorting
    filtered.sort((a, b) => {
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
    visibleCount.textContent = items.length;

    if (items.length === 0) {
      dealsGrid.innerHTML = '';
      emptyState.style.display = 'block';
      return;
    }

    emptyState.style.display = 'none';
    let html = '';

    if (type === 'coupons') {
      items.forEach((c) => {
        html += renderCouponCard(c);
      });
    } else {
      items.forEach((d, index) => {
        html += renderDealCard(d);

        // Inject Native Google Ad Card after every 6th deal (non-intrusive)
        if ((index + 1) % 6 === 0) {
          html += renderInFeedAdSlot();
        }
      });
    }

    dealsGrid.innerHTML = html;
    attachCardActionHandlers();
  }

  // 6. Template: Deal Card
  function renderDealCard(deal) {
    const safeTitle = escapeHtml(deal.title);
    const category = deal.category_label || 'Deal';
    const badge = deal.badge || 'Verified';
    const featuresList = (deal.features || [])
      .slice(0, 2)
      .map((f) => `<li>${escapeHtml(f)}</li>`)
      .join('');

    const waText = encodeURIComponent(`🔥 *HOT DEAL (${deal.discount}):* ${deal.title}\n💰 *Price:* ${deal.deal_price}\n🛒 *Buy:* ${deal.url}`);
    const waUrl = `https://api.whatsapp.com/send?text=${waText}`;

    return `
      <article class="deal-card" data-asin="${deal.asin}">
        <div class="card-image-wrap">
          <span class="card-badge">${badge}</span>
          <span class="card-discount-pill">${deal.discount}</span>
          <img src="${deal.image}" alt="${safeTitle}" class="card-img" loading="lazy" onerror="this.onerror=null; this.src='https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg';">
        </div>
        <div class="card-body">
          <div class="card-category">${category}</div>
          <h3 class="card-title" title="${safeTitle}">${safeTitle}</h3>
          
          <div class="card-price-row">
            <span class="card-deal-price">${deal.deal_price}</span>
            ${deal.original_price ? `<span class="card-mrp">${deal.original_price}</span>` : ''}
          </div>

          <ul class="card-features">
            ${featuresList}
          </ul>

          <div class="card-actions">
            <a href="${deal.url}" target="_blank" rel="noopener sponsored" class="btn-buy">
              🛒 GRAB DEAL
            </a>
            <a href="${waUrl}" target="_blank" rel="noopener" class="btn-icon-action" title="Share on WhatsApp">
              📲
            </a>
            <button class="btn-icon-action btn-copy-link" data-url="${deal.url}" title="Copy Direct Link">
              🔗
            </button>
          </div>
        </div>
      </article>
    `;
  }

  // 7. Template: Coupon Card
  function renderCouponCard(coupon) {
    return `
      <article class="coupon-card" data-code="${coupon.code}">
        <div class="coupon-header">
          <span class="coupon-store">🏷️ ${coupon.store}</span>
          <span class="coupon-discount">${coupon.discount}</span>
        </div>
        <h3 class="coupon-title">${escapeHtml(coupon.title)}</h3>
        <p class="coupon-desc">${escapeHtml(coupon.description)}</p>

        <div class="coupon-box">
          <span class="coupon-code">${coupon.code}</span>
          <button class="btn-copy-code" data-code="${coupon.code}" data-url="${coupon.url}">
            ✂️ COPY & ACTIVATE
          </button>
        </div>
      </article>
    `;
  }

  // 8. Template: Native In-Feed Ad Slot
  function renderInFeedAdSlot() {
    return `
      <div class="ad-card-item">
        <span class="ad-tag">SPONSORED ADVERTISEMENT</span>
        <div class="ad-mock-content">
          <p style="font-weight: 700; margin-bottom: 6px;">⚡ Featured Sponsor / Google Ad</p>
          <p style="font-size: 12px; color: var(--text-muted);">Responsive native card slot automatically monetized via Google AdSense.</p>
        </div>
      </div>
    `;
  }

  // 9. Card Action Handlers (Clipboard Copy, Toast)
  function attachCardActionHandlers() {
    // Copy Deal Link
    document.querySelectorAll('.btn-copy-link').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        const url = btn.getAttribute('data-url');
        copyToClipboard(url, 'Link copied to clipboard!');
      });
    });

    // Copy Coupon Code & Open Store Link
    document.querySelectorAll('.btn-copy-code').forEach((btn) => {
      btn.addEventListener('click', (e) => {
        e.preventDefault();
        const code = btn.getAttribute('data-code');
        const url = btn.getAttribute('data-url');

        copyToClipboard(code, `Coupon Code "${code}" Copied!`);
        btn.textContent = '✓ COPIED!';
        btn.classList.add('copied');

        // Open Amazon in new tab with the affiliate tag attached
        setTimeout(() => {
          window.open(url, '_blank', 'noopener,sponsored');
        }, 400);

        setTimeout(() => {
          btn.textContent = '✂️ COPY & ACTIVATE';
          btn.classList.remove('copied');
        }, 3000);
      });
    });
  }

  // 10. Toast Notification
  function copyToClipboard(text, message) {
    if (navigator.clipboard && window.isSecureContext) {
      navigator.clipboard.writeText(text);
    } else {
      const textarea = document.createElement('textarea');
      textarea.value = text;
      document.body.appendChild(textarea);
      textarea.select();
      document.execCommand('copy');
      document.body.removeChild(textarea);
    }
    showToast(message);
  }

  function showToast(message) {
    toastMsg.textContent = message;
    toast.classList.add('show');
    setTimeout(() => {
      toast.classList.remove('show');
    }, 2500);
  }

  function escapeHtml(str) {
    return (str || '')
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;');
  }

  // Fallbacks in case deals.json fails to load
  function getFallbackDeals() {
    return [
      {
        asin: 'B0G48KWP3C',
        title: 'boAt BassHeads 210 in-Ear Wired Earphones with Mic',
        category: 'audio',
        category_label: 'Audio & Sound',
        deal_price: '₹249',
        deal_price_num: 249,
        original_price: '₹599',
        discount: '58% OFF',
        discount_num: 58,
        image: 'https://m.media-amazon.com/images/I/61+btxzpfDL._SL1500_.jpg',
        url: 'https://amazon.in/dp/B0G48KWP3C?tag=dealcircuit08-21',
        badge: 'Loot Deal',
        features: ['10mm Dynamic Drivers', 'Super Extra Bass'],
        hotness: 94,
      },
    ];
  }

  function getFallbackCoupons() {
    return [
      {
        id: 'c1',
        code: 'IFB1000',
        store: 'Amazon India',
        title: 'Flat ₹1,000 Off on IFB Inverter Refrigerators',
        description: 'Apply coupon code at checkout for extra ₹1,000 discount.',
        category: 'kitchen',
        discount: '₹1,000 OFF',
        url: 'https://amazon.in/dp/B04EPNWNV?tag=dealcircuit08-21',
      },
    ];
  }
})();

