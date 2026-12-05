(function () {
  // Menú del celular
  var boton = document.querySelector('.menu-btn');
  var menu = document.getElementById('menu-principal');
  if (boton && menu) {
    boton.addEventListener('click', function () {
      var abierto = menu.classList.toggle('abierto');
      boton.setAttribute('aria-expanded', abierto ? 'true' : 'false');
    });
    menu.addEventListener('click', function (e) {
      if (e.target.tagName === 'A') {
        menu.classList.remove('abierto');
        boton.setAttribute('aria-expanded', 'false');
      }
    });
  }

  // Carruseles horizontales
  document.querySelectorAll('[data-carrusel]').forEach(function (carrusel) {
    var pista = carrusel.querySelector('.carrusel-pista');
    var anterior = carrusel.querySelector('.carrusel-prev');
    var siguiente = carrusel.querySelector('.carrusel-next');

    function actualizar() {
      var sobra = pista.scrollWidth - pista.clientWidth;
      carrusel.classList.toggle('sin-desplazamiento', sobra <= 2);
      anterior.disabled = pista.scrollLeft <= 2;
      siguiente.disabled = pista.scrollLeft >= sobra - 2;
    }
    function mover(direccion) {
      pista.scrollBy({ left: direccion * pista.clientWidth * 0.9, behavior: 'smooth' });
    }

    anterior.addEventListener('click', function () { mover(-1); });
    siguiente.addEventListener('click', function () { mover(1); });
    pista.addEventListener('scroll', actualizar, { passive: true });
    window.addEventListener('resize', actualizar);
    actualizar();
  });

  // Visor de imágenes ampliadas
  var visor = document.getElementById('visor');
  if (visor) {
    var imagen = document.getElementById('visor-img');
    var leyenda = document.getElementById('visor-leyenda');
    var previa = visor.querySelector('.visor-prev');
    var proxima = visor.querySelector('.visor-next');
    var cerrar = visor.querySelector('.visor-cerrar');
    var grupo = [];
    var indice = 0;

    function mostrar(i) {
      indice = (i + grupo.length) % grupo.length;
      var origen = grupo[indice];
      var foto = origen.querySelector('img');
      imagen.src = foto.currentSrc || foto.src;
      imagen.alt = foto.alt;
      leyenda.textContent = origen.getAttribute('data-leyenda') || '';
      leyenda.hidden = !leyenda.textContent;
    }

    document.querySelectorAll('[data-ampliar]').forEach(function (origen) {
      origen.addEventListener('click', function () {
        var carrusel = origen.closest('[data-carrusel]');
        grupo = Array.prototype.slice.call(
          (carrusel || document).querySelectorAll('[data-ampliar]')
        );
        var varias = grupo.length > 1;
        previa.hidden = !varias;
        proxima.hidden = !varias;
        mostrar(grupo.indexOf(origen));
        visor.showModal();
        document.body.style.overflow = 'hidden';
      });
    });

    previa.addEventListener('click', function () { mostrar(indice - 1); });
    proxima.addEventListener('click', function () { mostrar(indice + 1); });
    cerrar.addEventListener('click', function () { visor.close(); });
    visor.addEventListener('click', function (e) {
      if (e.target === visor) { visor.close(); }
    });
    visor.addEventListener('keydown', function (e) {
      if (grupo.length < 2) { return; }
      if (e.key === 'ArrowLeft') { mostrar(indice - 1); }
      if (e.key === 'ArrowRight') { mostrar(indice + 1); }
    });
    visor.addEventListener('close', function () {
      document.body.style.overflow = '';
      imagen.removeAttribute('src');
    });
  }
})();