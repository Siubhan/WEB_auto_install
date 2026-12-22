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
    if (!response.ok) {const error = await response.json().catch(() => ({})); throw new Error(error.error || 'Не удалось записаться.');}
    location.assign('/install');
  } catch (error) {
    statusEl.className='notice error';statusEl.textContent=error.message || 'Не удалось записаться. Обновите страницу.';
    enabled.forEach(b=>b.disabled=false);pending=false;
  }
}));
