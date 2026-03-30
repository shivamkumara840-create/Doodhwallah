function qs(sel, parent=document){ return parent.querySelector(sel); }
function qsa(sel, parent=document){ return [...parent.querySelectorAll(sel)]; }
function money(n){ return `₹${Number(n||0).toFixed(0)}`; }

function safeJsonGet(key, fallback){
  try{ const raw = localStorage.getItem(key); return raw ? JSON.parse(raw) : fallback; }catch(e){ return fallback; }
}

function getCSRFToken(){
  const match = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : '';
}

function getCart(){
  const cart = safeJsonGet('dw_cart', []);
  return Array.isArray(cart) ? cart : [];
}
function hasCartItems(){
  return getCart().some(i => Number(i && i.qty) > 0);
}
function setCart(cart){ localStorage.setItem('dw_cart', JSON.stringify(cart || [])); updateCartCount(); }
function updateCartCount(){
  const count = getCart().reduce((sum, i) => sum + (Number(i.qty)||0), 0);
  const el = document.getElementById('cartCount');
  if(el) el.textContent = count;
}
function addToCart(productId, qty=1){
  const q = Math.max(1, Number(qty || 1));
  const cart = getCart();
  const idx = cart.findIndex(x => x.id === productId);
  if(idx >= 0) cart[idx].qty += q; else cart.push({ id: productId, qty: q });
  setCart(cart);
  toast('Added to cart ✅');
}
function removeFromCart(productId){ setCart(getCart().filter(x => x.id !== productId)); }
function setQty(productId, qty){
  const cart = getCart();
  const idx = cart.findIndex(x => x.id === productId);
  if(idx === -1) return;
  const q = Number(qty);
  if(!Number.isFinite(q) || q <= 0){ cart.splice(idx,1); setCart(cart); return; }
  cart[idx].qty = q;
  setCart(cart);
}

function currentUser(){
  const user = window.DW_CURRENT_USER || safeJsonGet('dw_user_current', null);
  if(user && (user.is_staff || user.is_superuser)) return null;
  return user;
}
function getLocation(){ return safeJsonGet('dw_location', null); }
function setLocation(locObj){ localStorage.setItem('dw_location', JSON.stringify(locObj)); renderLocationChip(); }
function getAddress(){ return safeJsonGet('dw_address', null); }
function setAddress(addrObj){ localStorage.setItem('dw_address', JSON.stringify(addrObj)); }

function buildCheckout(delivery=16, handling=5){
  const cart = getCart();
  const items = cart.map(ci=>{
    const p = (window.DW_PRODUCTS || []).find(x=>x.id===ci.id);
    return p ? { id:p.id, name:p.name, price:p.price, unit:p.unit, rating:p.rating, category:p.category, img:(p.images&&p.images[0])?p.images[0]:'/static/assets/img/placeholder.png', qty:Number(ci.qty)||1 } : null;
  }).filter(Boolean);
  const subtotal = items.reduce((s,it)=> s + it.price*it.qty, 0);
  if(!items.length){
    clearCheckout();
    return null;
  }
  const total = subtotal + delivery + handling;
  const snap = { items, subtotal, delivery, handling, total, location:getLocation(), address:getAddress(), user:currentUser(), createdAt:new Date().toISOString() };
  localStorage.setItem('dw_checkout', JSON.stringify(snap));
  return snap;
}
function getCheckout(){ return safeJsonGet('dw_checkout', null); }
function clearCheckout(){ localStorage.removeItem('dw_checkout'); }

function toast(msg){
  let t = document.getElementById('dwToast');
  if(!t){
    t = document.createElement('div');
    t.id = 'dwToast';
    t.style.position = 'fixed'; t.style.right = '16px'; t.style.bottom = '16px'; t.style.zIndex = '9999'; t.style.padding = '12px 14px'; t.style.borderRadius = '14px'; t.style.background = 'rgba(255,255,255,0.85)'; t.style.border = '1px solid rgba(13,27,42,0.12)'; t.style.boxShadow = '0 18px 50px rgba(13,27,42,0.14)'; t.style.backdropFilter = 'blur(10px)'; t.style.fontWeight = '900';
    document.body.appendChild(t);
  }
  t.textContent = msg; t.style.opacity = '1'; t.style.transform = 'translateY(0)';
  clearTimeout(window.__dw_toast);
  window.__dw_toast = setTimeout(()=>{ t.style.opacity='0'; t.style.transform='translateY(6px)'; }, 1800);
}

function setupReveal(){
  const items = qsa('.reveal');
  if(!('IntersectionObserver' in window)){ items.forEach(i=>i.classList.add('show')); return; }
  const obs = new IntersectionObserver(entries=>{ entries.forEach(e=>{ if(e.isIntersecting) e.target.classList.add('show'); }); }, { threshold: 0.12 });
  items.forEach(i=>obs.observe(i));
}
function setupMobileMenu(){ const btn = document.getElementById('hamburger'); const menu = document.getElementById('mobileMenu'); if(!btn || !menu) return; btn.addEventListener('click', ()=> menu.classList.toggle('open')); }

function renderLocationChip(returnHtml=false){
  const loc = getLocation();
  const text = (loc && loc.area) ? loc.area : 'Select Location';
  const html = `<a class="btn" href="/location/" id="dwLocChip">📍 ${text}</a>`;
  if(returnHtml) return html;
  const chip = document.getElementById('dwLocChip'); if(chip) chip.innerHTML = `📍 ${text}`;
  const t1 = document.getElementById('dwLocationText'); if(t1) t1.textContent = text;
  const t2 = document.getElementById('dwLocationTextMobile'); if(t2) t2.textContent = text;
}

function updateAuthUI(){
  const user = currentUser();
  const authSlot = document.getElementById('authSlot');
  const authSlotMobile = document.getElementById('authSlotMobile');
  const firstName = user && user.name ? String(user.name).split(' ')[0] : 'User';
  if(authSlot){
    authSlot.innerHTML = user
      ? `${renderLocationChip(true)}<div class="nav-user-menu"><button class="nav-user-toggle" type="button" aria-label="Open profile menu"><span class="nav-user-greet">Hi, ${firstName}</span></button><div class="nav-user-dropdown"><a class="dropdown-link" href="/profile/">My Profile</a><a class="dropdown-link logout-link" href="/logout/" id="logoutBtn">Logout</a></div></div>`
      : `${renderLocationChip(true)}<a class="btn" href="/login/">User Login</a><a class="btn primary" href="/signup/">Sign Up</a>`;
  }
  if(authSlotMobile){
    authSlotMobile.innerHTML = user
      ? `<span class="mobile-hello">Hi, ${firstName}</span><a href="/profile/">My Profile</a><a href="/logout/" id="logoutBtnMobile">Logout</a><a href="/location/">Select Location</a>`
      : `<a href="/login/">User Login</a><a href="/signup/">Sign Up</a><a href="/location/">Select Location</a>`;
  }
  renderLocationChip();
  setupProfileMenu();
}

function setupProfileMenu(){
  document.querySelectorAll('.nav-user-menu').forEach(menu => {
    const toggle = menu.querySelector('.nav-user-toggle');
    if(!toggle || toggle.dataset.bound === '1') return;
    toggle.dataset.bound = '1';
    toggle.addEventListener('click', (e) => {
      e.preventDefault();
      e.stopPropagation();
      document.querySelectorAll('.nav-user-menu.open').forEach(other => {
        if(other !== menu) other.classList.remove('open');
      });
      menu.classList.toggle('open');
    });
  });
  if(!window.__dwProfileMenuBound){
    window.__dwProfileMenuBound = true;
    document.addEventListener('click', (e) => {
      document.querySelectorAll('.nav-user-menu.open').forEach(menu => {
        if(!menu.contains(e.target)) menu.classList.remove('open');
      });
    });
  }
}

document.addEventListener('DOMContentLoaded', ()=>{
  const currentUserNode = document.getElementById('dw-current-user');
  const flashNode = document.getElementById('dw-flash-messages');
  if(currentUserNode && !window.DW_CURRENT_USER){
    try{ window.DW_CURRENT_USER = JSON.parse(currentUserNode.textContent || 'null'); }catch(e){ window.DW_CURRENT_USER = null; }
  }
  if(flashNode && !window.DW_FLASH_MESSAGES){
    try{ window.DW_FLASH_MESSAGES = JSON.parse(flashNode.textContent || '[]'); }catch(e){ window.DW_FLASH_MESSAGES = []; }
  }
  if(window.DW_CURRENT_USER){
    try{ localStorage.setItem('dw_user_current', JSON.stringify(window.DW_CURRENT_USER)); }catch(e){}
  }else{
    try{ localStorage.removeItem('dw_user_current'); }catch(e){}
  }
  updateCartCount();
  setupReveal();
  setupMobileMenu();
  updateAuthUI();
  renderLocationChip();
  ensureFooter();
  showFlashMessages();
});


function showFlashMessages(){
  const flashes = window.DW_FLASH_MESSAGES || [];
  if(!Array.isArray(flashes) || !flashes.length) return;
  flashes.forEach((item, idx) => {
    setTimeout(() => toast(item && item.text ? item.text : 'Done'), idx * 350);
  });
}

function ensureFooter(){
  let footer = document.getElementById('siteFooter');
  if(!footer){
    footer = document.createElement('footer');
    footer.id = 'siteFooter';
    document.body.appendChild(footer);
  }
  if(footer.dataset.enhanced === '1') return;
  footer.dataset.enhanced = '1';
  footer.className = 'site-footer';
  footer.innerHTML = `
    <div class="footer-shell container">
      <div class="footer-topline">
        <span>Fresh dairy products</span>
        <span>Daily doorstep delivery</span>
        <span>Trusted quality</span>
      </div>
      <div class="footer-grid-premium">
        <div class="footer-col footer-brand-col">
          <div class="footer-brand-row">
            <img src="/static/assets/img/logo.png" alt="Doodhwallah Logo" class="footer-logo-img">
            <div>
              <h2>Doodhwallah</h2>
              <p>Fresh Milk Delivery</p>
            </div>
          </div>
          <p class="footer-intro">Farm-fresh milk, curd, paneer, ghee and daily essentials delivered with care, hygiene and timely service.</p>
          <div class="footer-address-card">
            <h4>Address</h4>
            <p>AP Block, Pitampura, Delhi - 110034</p>
          </div>
          <div class="footer-address-card">
            <h4>Contact</h4>
            <p><a href="tel:+919625338054">Call: +91 96253 38054</a><br><a href="https://wa.me/919625338054" target="_blank" rel="noopener">WhatsApp: +91 96253 38054</a><br><a href="mailto:support@doodhwallah.com">support@doodhwallah.com</a></p>
          </div>
        </div>

        <div class="footer-col">
          <h3>Shop Categories</h3>
          <ul>
            <li><a href="/products/?cat=Milk">Milk</a></li>
            <li><a href="/products/?cat=Curd%20%26%20Lassi">Curd &amp; Lassi</a></li>
            <li><a href="/products/?cat=Paneer%20%26%20Cheese">Paneer &amp; Cheese</a></li>
            <li><a href="/products/?cat=Ghee%20%26%20Butter">Ghee &amp; Butter</a></li>
            <li><a href="/products/?cat=Daily%20Essentials">Daily Essentials</a></li>
            <li><a href="/products/">Explore All Products</a></li>
          </ul>
        </div>

        <div class="footer-col">
          <h3>Quick Links</h3>
          <ul>
            <li><a href="/">Home</a></li>
            <li><a href="/products/">Products</a></li>
            <li><a href="/contact/">Contact Us</a></li>
            <li><a href="/profile/">My Profile</a></li>
            <li><a href="/orders/">My Orders</a></li>
            <li><a href="/cart/">View Cart</a></li>
          </ul>
        </div>

        <div class="footer-col">
          <h3>Connect Now</h3>
          <div class="footer-feature-list">
            <div class="footer-feature-item"><span>🥛</span><div><strong>Farm Fresh Quality</strong><small>Carefully selected dairy products every day.</small></div></div>
            <div class="footer-feature-item"><span>🚚</span><div><strong>Fast Delivery</strong><small>Reliable doorstep delivery for your daily needs.</small></div></div>
            <div class="footer-feature-item"><span>💬</span><div><strong>Instant Support</strong><small>Call or WhatsApp us directly for quick help.</small></div></div>
          </div>
          <div class="footer-socials">
            <a href="tel:+919625338054" aria-label="Call Doodhwallah">📞 Call</a>
            <a href="https://wa.me/919625338054" target="_blank" rel="noopener" aria-label="WhatsApp Doodhwallah">🟢 WhatsApp</a>
            <a href="mailto:support@doodhwallah.com" aria-label="Email Doodhwallah">✉️ Email</a>
            <a href="https://maps.google.com/?q=AP+Block+Pitampura+Delhi+110034" target="_blank" rel="noopener" aria-label="Open address in Maps">📍 Maps</a>
          </div>
        </div>
      </div>
    </div>
    <div class="footer-bottom-bar">
      <div class="container footer-bottom-inner">
        <p>© <span id="year"></span> Doodhwallah. All rights reserved.</p>
        <p>Call / WhatsApp: 9625338054</p>
      </div>
    </div>`;
const year = document.getElementById('year');
  if(year) year.textContent = new Date().getFullYear();
}
