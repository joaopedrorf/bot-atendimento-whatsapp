// Simulador do chat. Monta cada balão com textContent (nunca innerHTML):
// o que a pessoa digita nunca vira código na página.
const conversa = document.getElementById('conversa');
const formulario = document.getElementById('formulario');
const campo = document.getElementById('texto');

function balao(texto, lado) {
  const div = document.createElement('div');
  div.className = 'balao ' + lado;
  // *negrito* do WhatsApp vira <strong>, sem usar HTML vindo de fora
  texto.split(/(\*[^*\n]+\*)/).forEach((parte) => {
    if (/^\*[^*\n]+\*$/.test(parte)) {
      const forte = document.createElement('strong');
      forte.textContent = parte.slice(1, -1);
      div.appendChild(forte);
    } else {
      div.appendChild(document.createTextNode(parte));
    }
  });
  const hora = document.createElement('span');
  hora.className = 'hora';
  hora.textContent = new Date().toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit' });
  div.appendChild(hora);
  conversa.appendChild(div);
  conversa.scrollTop = conversa.scrollHeight;
}

async function enviar(texto, mostrar = true) {
  if (mostrar) balao(texto, 'eu');
  const digitando = document.createElement('div');
  digitando.className = 'balao bot digitando';
  digitando.textContent = 'digitando…';
  conversa.appendChild(digitando);
  try {
    const resp = await fetch('/api/mensagem', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ texto }),
    });
    const dados = await resp.json();
    digitando.remove();
    for (const r of dados.respostas || []) balao(r, 'bot');
  } catch (e) {
    digitando.remove();
    balao('Sem conexão. Tente de novo.', 'bot');
  }
}

formulario.addEventListener('submit', (ev) => {
  ev.preventDefault();
  const texto = campo.value.trim();
  if (!texto) return;
  campo.value = '';
  enviar(texto);
});

enviar('menu', false);
