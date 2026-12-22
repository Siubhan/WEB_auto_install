'use strict';
const basket = new Map();
const basketEl = document.getElementById('basket');
const statusEl = document.getElementById('basket-status');
const purchase = document.getElementById('purchase');
const install = document.getElementById('install');
const buttons = [...document.querySelectorAll('.add-product')];
const money = new Intl.NumberFormat('ru-RU', { style: 'currency', currency: 'RUB', minimumFractionDigits: 0, maximumFractionDigits: 2 });
let pending = false;
const filters = document.querySelector('.filters');
if (window.matchMedia('(max-width: 850px)').matches) filters.open = false;
const mobileCart = document.getElementById('mobile-cart');
function el(tag, text, cls) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (cls) node.className = cls;
  return node;
}
function render() {
  basketEl.replaceChildren();
  let total = 0, count = 0;
  if (!basket.size) basketEl.append(el('p', 'Добавьте устройства из каталога.', 'empty-note'));
  for (const [id, item] of basket) {
    total += item.price * item.qty; count += item.qty;
    const row = el('div', undefined, 'basket-item');
    const name = el('div', item.name, 'basket-name');
    const remove = el('button', '×', 'remove');
    remove.type = 'button'; remove.disabled = pending;
    remove.setAttribute('aria-label', 'Удалить ' + item.name);
    remove.addEventListener('click', () => { basket.delete(id); render(); });
    const price = el('small', money.format(item.price * item.qty));
    const input = el('input'); input.type = 'number';
    input.min = '1'; input.max = String(item.max); input.value = String(item.qty);
    input.disabled = pending; input.setAttribute('aria-label','Количество ' + item.name);
    input.addEventListener('change', () => {
      item.qty = Math.max(1, Math.min(item.max, Math.trunc(Number(input.value)) || 1));
      render();
    });
    row.append(name,remove,price,input);basketEl.append(row);
  }
  document.getElementById('basket-count').textContent = String(count);
  document.getElementById('mobile-count').textContent = String(count);
  mobileCart.hidden = !count;
  document.getElementById('basket-total').textContent = money.format(total);
  purchase.disabled = install.disabled = pending || !basket.size;
  buttons.forEach(b => {
    const item = basket.get(Number(b.dataset.id));
    b.disabled = pending || Number(b.dataset.stock) <= 0 || (item && item.qty >= item.max);
    b.textContent = item ? 'Добавить ещё' : '+ В корзину';
  });
}
buttons.forEach(b => b.addEventListener('click', () => {
  const id = Number(b.dataset.id), max = Math.min(100, Math.floor(Number(b.dataset.stock)));
  if (!Number.isInteger(id) || !(max > 0) || pending) return;
  if (!basket.has(id)) basket.set(id,{name:b.dataset.name,price:Number(b.dataset.price)||0,qty:1,max});
  else basket.get(id).qty = Math.min(max,basket.get(id).qty+1);
  statusEl.textContent = ''; render();
}));
async function submit(mode) {
  if (pending || !basket.size) return;
  if (mode === 'buy' && !confirm('Подтвердите покупку выбранных устройств без установки.')) return;
  pending = true; statusEl.className = 'notice'; statusEl.textContent = 'Отправляем заказ…';render();
  try {
    const data = [...basket].map(([id,item]) => ({'Артикул':id,'Количество':item.qty}));
    const response = await fetch(mode === 'buy' ? '/buy' : '/', {method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
    if (!response.ok) {const error = await response.json().catch(() => ({})); throw new Error(error.error || 'Не удалось оформить заказ. Проверьте соединение и попробуйте снова.');}
    if (mode === 'install') {location.assign('/schedule');return;}
    basket.clear();statusEl.className='notice success';statusEl.textContent='Заказ оформлен. Он появится во вкладке «Записи».';
  } catch (error) {
    statusEl.className='notice error';statusEl.textContent=error.message || 'Не удалось оформить заказ.';
  } finally {pending=false;render();}
}
purchase.addEventListener('click',()=>submit('buy'));
install.addEventListener('click',()=>submit('install'));
render();
