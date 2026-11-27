/**
 * app.js - 学术汇报交互控制器
 * 处理键盘翻页、全屏、视口缩放、证据卡放大与引文弹窗
 */

let currentPage = 1;
const totalPages = PAGES.length;

function initDeck() {
  resizeStage();
  window.addEventListener("resize", resizeStage);
  setupKeyboard();
  renderCurrentSlide();
}

function resizeStage() {
  const stage = document.getElementById("stage");
  if (!stage) return;
  const baseW = 1920;
  const baseH = 1080;
  const scale = Math.min(window.innerWidth / baseW, window.innerHeight / baseH);
  stage.style.transform = `scale(${scale}) translate(-50%, -50%)`;
  stage.style.position = "absolute";
  stage.style.left = "50%";
  stage.style.top = "50%";
  stage.style.transformOrigin = "0 0";
}

function setupKeyboard() {
  window.addEventListener("keydown", (e) => {
    // 弹窗打开时优先响应 Escape
    const modal = document.getElementById("deckModal");
    if (modal && modal.classList.contains("active")) {
      if (e.key === "Escape") {
        closeModal();
        return;
      }
    }

    if (e.key === "ArrowRight" || e.key === " " || e.key === "PageDown") {
      e.preventDefault();
      nextSlide();
    } else if (e.key === "ArrowLeft" || e.key === "PageUp") {
      e.preventDefault();
      prevSlide();
    } else if (e.key.toLowerCase() === "f") {
      e.preventDefault();
      toggleFullscreen();
    } else if (e.key.toLowerCase() === "r") {
      e.preventDefault();
      showNotes();
    } else if (e.key.toLowerCase() === "g") {
      e.preventDefault();
      toggleGuides();
    }
  });
}

function renderCurrentSlide() {
  const slides = document.querySelectorAll(".slide");
  slides.forEach((slide) => {
    const pageNum = parseInt(slide.getAttribute("data-page"), 10);
    if (pageNum === currentPage) {
      slide.classList.add("active");
    } else {
      slide.classList.remove("active");
    }
  });
  updateFooter();
  updateControls();
}

function updateControls() {
  const prevBtn = document.getElementById("prevBtn");
  const nextBtn = document.getElementById("nextBtn");
  if (prevBtn) {
    prevBtn.style.opacity = (currentPage === 1) ? "0.4" : "1";
    prevBtn.style.cursor = (currentPage === 1) ? "not-allowed" : "pointer";
  }
  if (nextBtn) {
    nextBtn.style.opacity = (currentPage === totalPages) ? "0.4" : "1";
    nextBtn.style.cursor = (currentPage === totalPages) ? "not-allowed" : "pointer";
  }
}

function nextSlide() {
  if (currentPage < totalPages) {
    currentPage++;
    renderCurrentSlide();
  }
}

function prevSlide() {
  if (currentPage > 1) {
    currentPage--;
    renderCurrentSlide();
  }
}

function updateFooter() {
  const folioEl = document.querySelector(`.slide[data-page="${currentPage}"] .folio`);
  if (folioEl) {
    folioEl.innerHTML = `${String(currentPage).padStart(2, '0')} <i>/ ${String(totalPages).padStart(2, '0')}</i>`;
  }
}

function toggleFullscreen() {
  if (!document.fullscreenElement) {
    document.documentElement.requestFullscreen().catch(() => {});
  } else {
    if (document.exitFullscreen) {
      document.exitFullscreen().catch(() => {});
    }
  }
}

function toggleGuides() {
  const grid = document.getElementById("guideGrid");
  if (grid) {
    grid.classList.toggle("active");
  }
}

/* 证据卡多媒体浮层放大 */
function zoomEvidence(src, title, caption) {
  const modal = document.getElementById("deckModal");
  const modalContent = document.getElementById("modalContent");
  if (!modal || !modalContent) return;

  modalContent.innerHTML = `
    <h2 class="modal-title">${title}</h2>
    <img src="${src}" class="modal-image" alt="${title}" />
    <p class="modal-body">${caption}</p>
  `;
  modal.classList.add("active");
}

/* 学术引用互证弹窗 */
function showCitation(citeId) {
  const cite = CITATIONS[citeId];
  const modal = document.getElementById("deckModal");
  const modalContent = document.getElementById("modalContent");
  if (!modal || !modalContent || !cite) return;

  modalContent.innerHTML = `
    <h2 class="modal-title">学术引文核验 [${cite.id}]</h2>
    <div class="modal-body" style="font-size: 20px; line-height: 1.8;">
      <p><strong>著者：</strong>${cite.author}</p>
      <p><strong>题名：</strong>${cite.title}</p>
      <p><strong>来源：</strong>${cite.source} (${cite.year})</p>
      ${cite.doi ? `<p><strong>DOI：</strong><code>${cite.doi}</code></p>` : ''}
      ${cite.note ? `<p style="margin-top: 14px; padding: 12px; background: #f1f5f9; border-radius: 6px;"><strong>考据要点：</strong>${cite.note}</p>` : ''}
    </div>
  `;
  modal.classList.add("active");
}

/* 演讲者备忘与论证出处 */
function showNotes() {
  const pageData = PAGES[currentPage - 1];
  const modal = document.getElementById("deckModal");
  const modalContent = document.getElementById("modalContent");
  if (!modal || !modalContent || !pageData) return;

  modalContent.innerHTML = `
    <h2 class="modal-title">第 ${pageData.page} 页演讲者备忘与依据</h2>
    <div class="modal-body" style="font-size: 20px; line-height: 1.8;">
      <p><strong>讲稿要点：</strong>${pageData.speaking_focus || '无专项目标'}</p>
      <p style="margin-top: 14px;"><strong>论证出处对应：</strong><code>${pageData.proposal_source || '开题全案'}</code></p>
    </div>
  `;
  modal.classList.add("active");
}

function closeModal() {
  const modal = document.getElementById("deckModal");
  if (modal) {
    modal.classList.remove("active");
  }
}

window.addEventListener("DOMContentLoaded", initDeck);
