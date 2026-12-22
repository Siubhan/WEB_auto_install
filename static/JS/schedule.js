'use strict';
const slots = [...document.querySelectorAll('button[data-slot]')];
const statusEl = document.getElementById('schedule-status');
let pending = false;
slots.forEach(button => button.addEventListener('click', async () => {
  if (pending || button.disabled || !confirm('Подтвердите запись на выбранное время.')) return;
  pending = true; const enabled = slots.filter(b => !b.disabled); enabled.forEach(b => b.disabled=true);
  statusEl.className='notice'; statusEl.textContent = 'Сохраняем запись…';
  try {
    const response=await fetch('/schedule',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({id:Number(button.dataset.slot)})});
    if (!response.ok) throw new Error('Request failed');
    location.assign('/install');
  } catch {
    statusEl.className='notice error';statusEl.textContent='Не удалось записаться. Возможно, это время уже занято. Обновите страницу для проверки.';
    enabled.forEach(b=>b.disabled=false);pending=false;
  }
}));
