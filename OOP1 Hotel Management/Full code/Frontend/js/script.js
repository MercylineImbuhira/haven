document.addEventListener("DOMContentLoaded", () => {
  // Highlight current page in sidebar
  const currentPage = document.body.dataset.page;
  document.querySelectorAll("[data-nav]").forEach((link) => {
    if (link.dataset.nav === currentPage) {
      link.classList.add("active");
      link.setAttribute("aria-current", "page");
    }
  });

  // Display today's date and year
  const dateElement = document.getElementById("todayDate");
  const yearElement = document.getElementById("currentYear");
  if (dateElement) {
    dateElement.textContent = new Intl.DateTimeFormat(undefined, {
      day: "numeric",
      month: "short",
      year: "numeric"
    }).format(new Date());
  }
  if (yearElement) {
    yearElement.textContent = new Date().getFullYear();
  }

  // Mobile sidebar toggle
  const menuToggle = document.getElementById("menuToggle");
  const sidebar = document.getElementById("sidebar");
  if (menuToggle && sidebar) {
    menuToggle.addEventListener("click", () => {
      const isOpen = sidebar.classList.toggle("open");
      menuToggle.setAttribute("aria-expanded", String(isOpen));
    });
  }

  // Open / Close native HTML5 <dialog> modals
  document.querySelectorAll("[data-open-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dialog = document.getElementById(btn.dataset.openDialog);
      if (dialog) dialog.showModal();
    });
  });

  document.querySelectorAll("[data-close-dialog]").forEach((btn) => {
    btn.addEventListener("click", () => {
      const dialog = btn.closest("dialog");
      if (dialog) dialog.close();
    });
  });

  // Populate Edit Customer modal
  document.querySelectorAll("[data-edit-customer]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("editCustId").value = btn.dataset.id;
      document.getElementById("editCustFirst").value = btn.dataset.first;
      document.getElementById("editCustLast").value = btn.dataset.last;
      document.getElementById("editCustEmail").value = btn.dataset.email;
      document.getElementById("editCustPhone").value = btn.dataset.phone;
      document.getElementById("editCustAddress").value = btn.dataset.address;
      document.getElementById("editCustomerDialog").showModal();
    });
  });

  // Populate Edit Room modal
  document.querySelectorAll("[data-edit-room]").forEach((btn) => {
    btn.addEventListener("click", () => {
      document.getElementById("editRoomId").value = btn.dataset.id;
      document.getElementById("editRoomNumber").value = btn.dataset.number;
      document.getElementById("editRoomType").value = btn.dataset.type;
      document.getElementById("editRoomPrice").value = btn.dataset.price;
      document.getElementById("editRoomCapacity").value = btn.dataset.capacity;
      document.getElementById("editRoomStatus").value = btn.dataset.status;
      document.getElementById("editRoomDialog").showModal();
    });
  });
});
