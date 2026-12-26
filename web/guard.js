// Plain old script on purpose: it speaks up where the page's own modules cannot run or did not arrive.
window.addEventListener('load', function () {
  if (window.beatTest) return;
  var box = document.getElementById('beatError');
  box.textContent = '화면을 열지 못했어요. 새로고침해 보고, 그래도 안 되면 최신 Safari(16.4 이상), Chrome, Edge, Firefox에서 열어 주세요.';
  box.hidden = false;
  box.removeAttribute('hidden');
});
