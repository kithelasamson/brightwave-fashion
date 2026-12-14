
/* =====================================================
   BRIGHTWAVE FASHION
   Main JavaScript
   ===================================================== */

document.addEventListener("DOMContentLoaded", function () {

    const menuToggle = document.getElementById("menuToggle");
    const mainNav = document.getElementById("mainNav");

    // Mobile navigation
    if (menuToggle && mainNav) {

        menuToggle.addEventListener("click", function () {

            const isOpen = mainNav.classList.toggle("active");

            menuToggle.setAttribute(
                "aria-expanded",
                String(isOpen)
            );

        });

        // Close mobile navigation after selecting a link.
        mainNav.querySelectorAll("a").forEach(function (link) {

            link.addEventListener("click", function () {

                mainNav.classList.remove("active");

                menuToggle.setAttribute(
                    "aria-expanded",
                    "false"
                );

            });

        });

    }

    // Close mobile navigation when clicking outside it.
    document.addEventListener("click", function (event) {

        if (!menuToggle || !mainNav) {
            return;
        }

        const clickedInside =
            menuToggle.contains(event.target) ||
            mainNav.contains(event.target);

        if (!clickedInside) {

            mainNav.classList.remove("active");

            menuToggle.setAttribute(
                "aria-expanded",
                "false"
            );

        }

    });

    // Prevent accidental navigation to empty links.
    document.querySelectorAll('a[href="#"]').forEach(function (link) {

        link.addEventListener("click", function (event) {
            event.preventDefault();
        });

    });

    console.log("BrightWave Fashion JavaScript loaded successfully.");

});
