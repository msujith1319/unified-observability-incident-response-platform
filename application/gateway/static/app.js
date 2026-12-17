const $ = id => document.getElementById(id);
const state = {products: [], orders: [], ready: false, submitting: false};
const money = pence => new Intl.NumberFormat('en-GB', {style: 'currency', currency: 'GBP'}).format(pence / 100);
const element = (tag, text, className) => {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
};
function notice(message, isError = false) {
  $('notice').textContent = message;
  $('notice').classList.toggle('error', isError);
}
async function api(path, options) {
  const response = await fetch(path, {...options, signal: AbortSignal.timeout(12000)});
  const body = await response.json();
  if (!response.ok) {
    const reason = typeof body.detail === 'string' ? body.detail : 'Please check the supplied values.';
    throw Error(reason);
  }
  return body;
}
function setHealth(ready, label) {
  state.ready = ready;
  const status = $('health');
  status.replaceChildren(element('i'), document.createTextNode(label));
  status.className = 'health ' + (ready ? 'ok' : 'error');
  updateEstimate();
}
function updateEstimate() {
  const item = state.products.find(p => p.id === $('product').value);
  const qty = Number($('quantity').value);
  const valid = Number.isInteger(qty) && qty >= 1 && qty <= 100;
  $('estimate').textContent = money(item && valid ? item.price_pence * qty : 0);
  $('submit-order').disabled = !state.ready || !item || !valid || state.submitting;
}
function renderProducts() {
  const selected = $('product').value;
  $('products').replaceChildren();
  $('product').replaceChildren(new Option('Choose a product', ''));
  for (const item of state.products) {
    $('product').append(new Option(item.name, item.id));
    const card = element('article', undefined, 'product-card');
    card.append(element('small', item.category), element('h3', item.name));
    const row = element('div', undefined, 'price-row');
    const button = element('button', 'Select');
    button.type = 'button';
    button.addEventListener('click', () => {
      $('product').value = item.id;
      updateEstimate();
      $('customer').focus();
    });
    row.append(element('strong', money(item.price_pence)), button);
    card.append(row);
    $('products').append(card);
  }
  if (!state.products.length) $('products').append(element('p', 'No products available.'));
  if (state.products.some(p => p.id === selected)) $('product').value = selected;
  $('product-count').textContent = state.products.length;
  updateEstimate();
}
function renderOrders() {
  $('orders').replaceChildren();
  $('order-count').textContent = state.orders.length;
  $('order-value').textContent = money(state.orders.reduce((sum, o) => sum + o.total_pence, 0));
  for (const order of state.orders) {
    const row = element('tr');
    for (const value of [order.id.slice(0, 8), order.customer, order.product_name, order.quantity, money(order.total_pence)]) row.append(element('td', value));
    const status = element('td');
    status.append(element('span', order.status, 'tag'));
    row.append(status, element('td', new Date(order.created_at).toLocaleString('en-GB')));
    $('orders').append(row);
  }
  if (!state.orders.length) {
    const row = element('tr');
    const cell = element('td', 'No orders yet. Create your first order.', 'empty');
    cell.colSpan = 7;
    row.append(cell);
    $('orders').append(row);
  }
}
async function refresh(clearNotice = true) {
  $('refresh').disabled = true;
  if (clearNotice) notice('');
  try {
    await api('/ready');
    [state.products, state.orders] = await Promise.all([api('/products'), api('/orders')]);
    renderProducts(); renderOrders();
    setHealth(true, 'Services ready');
  } catch (error) {
    setHealth(false, 'Service unavailable');
    notice('Could not load live data: ' + error.message + '. Select Refresh to retry.', true);
    if (!state.products.length) $('products').replaceChildren(element('p','Products unavailable.'));
    if (!state.orders.length) {
      const row = element('tr');
      const cell = element('td','Orders unavailable.','empty');
      cell.colSpan = 7; row.append(cell); $('orders').replaceChildren(row);
    }
  } finally { $('refresh').disabled = false; }
}
$('refresh').addEventListener('click', () => refresh());
$('product').addEventListener('change', updateEstimate);
$('quantity').addEventListener('input', updateEstimate);
$('order-form').addEventListener('submit', async event => {
  event.preventDefault();
  if (state.submitting || !state.ready) return;
  const data = {customer: $('customer').value.trim(), product_id: $('product').value, quantity: Number($('quantity').value)};
  if (!data.customer) {notice('Please enter a customer name.', true); return;}
  state.submitting = true; updateEstimate();
  try {
    const order = await api('/orders', {method:'POST', headers:{'Content-Type':'application/json'}, body:JSON.stringify(data)});
    $('order-form').reset();
    notice('Order ' + order.id.slice(0, 8) + ' created successfully.');
    await refresh(false);
  } catch (error) {notice('Order creation failed: ' + error.message, true);}
  finally {state.submitting = false; updateEstimate();}
});
refresh();
