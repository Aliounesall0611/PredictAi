"use strict";


/* ============================================================
   PREDICTAI
   PHASE 15
   UX / ACCESSIBILITÉ GLOBALE
============================================================ */


(() => {

    /* ========================================================
       OUTILS
    ======================================================== */

    const getLiveRegion = () => {
        return document.getElementById(
            "global-live-region"
        );
    };


    const announce = (
        message,
        priority = "polite"
    ) => {

        const liveRegion =
            getLiveRegion();

        if (
            !liveRegion
            || !message
        ) {
            return;
        }

        liveRegion.setAttribute(
            "aria-live",
            priority
        );

        /*
         * On vide puis on réinjecte le texte
         * afin que les lecteurs d'écran annoncent
         * aussi deux messages identiques successifs.
         */
        liveRegion.textContent = "";

        window.setTimeout(
            () => {
                liveRegion.textContent =
                    String(
                        message
                    );
            },
            30
        );
    };


    /* ========================================================
       API UX GLOBALE
    ======================================================== */

    window.PredictAIUX = {
        announce
    };


    /* ========================================================
       ARIA-CURRENT
    ======================================================== */

    const enhanceActiveNavigation = () => {

        document
            .querySelectorAll(
                ".navbar .nav-link.active"
            )
            .forEach(
                (link) => {

                    if (
                        !link.hasAttribute(
                            "aria-current"
                        )
                    ) {
                        link.setAttribute(
                            "aria-current",
                            "page"
                        );
                    }

                }
            );

    };


    /* ========================================================
       TABLEAUX RESPONSIVES ACCESSIBLES
    ======================================================== */

    const enhanceResponsiveTables = () => {

        document
            .querySelectorAll(
                ".table-responsive"
            )
            .forEach(
                (wrapper) => {

                    const isOverflowing =
                        (
                            wrapper.scrollWidth
                            > wrapper.clientWidth
                            + 2
                        );

                    if (
                        isOverflowing
                    ) {

                        wrapper.setAttribute(
                            "tabindex",
                            "0"
                        );

                        wrapper.setAttribute(
                            "role",
                            "region"
                        );

                        wrapper.setAttribute(
                            "data-pa-overflow",
                            "true"
                        );


                        if (
                            !wrapper.hasAttribute(
                                "aria-label"
                            )
                        ) {

                            const table =
                                wrapper.querySelector(
                                    "table"
                                );

                            const caption =
                                table
                                    ?.querySelector(
                                        "caption"
                                    )
                                    ?.textContent
                                    ?.trim();

                            wrapper.setAttribute(
                                "aria-label",
                                caption
                                || (
                                    "Tableau de données "
                                    + "défilable horizontalement"
                                )
                            );

                        }

                    } else {

                        if (
                            wrapper.getAttribute(
                                "data-pa-overflow"
                            )
                            === "true"
                        ) {

                            wrapper.removeAttribute(
                                "tabindex"
                            );

                            wrapper.removeAttribute(
                                "role"
                            );

                            wrapper.removeAttribute(
                                "data-pa-overflow"
                            );

                        }

                    }

                }
            );

    };


    /* ========================================================
       FORMULAIRES INVALIDES
    ======================================================== */

    const enhanceInvalidFields = () => {

        const invalidFields =
            document.querySelectorAll(
                [
                    ".form-control.is-invalid",
                    ".form-select.is-invalid",
                    "input[aria-invalid='true']",
                    "select[aria-invalid='true']",
                    "textarea[aria-invalid='true']"
                ].join(",")
            );


        invalidFields.forEach(
            (
                field,
                index
            ) => {

                field.setAttribute(
                    "aria-invalid",
                    "true"
                );


                const container =
                    field.closest(
                        ".mb-3, .mb-4, .form-group, .col, [class*='col-']"
                    )
                    || field.parentElement;


                if (
                    !container
                ) {
                    return;
                }


                const error =
                    container.querySelector(
                        ".invalid-feedback"
                    );


                if (
                    !error
                ) {
                    return;
                }


                if (
                    !error.id
                ) {
                    error.id =
                        `pa-field-error-${index + 1}`;
                }


                const existingDescription =
                    (
                        field.getAttribute(
                            "aria-describedby"
                        )
                        || ""
                    )
                    .split(/\s+/)
                    .filter(Boolean);


                if (
                    !existingDescription.includes(
                        error.id
                    )
                ) {

                    existingDescription.push(
                        error.id
                    );

                    field.setAttribute(
                        "aria-describedby",
                        existingDescription.join(
                            " "
                        )
                    );

                }

            }
        );

    };


    /* ========================================================
       FOCUS SUR LA PREMIÈRE ERREUR DE FORMULAIRE
    ======================================================== */

    const focusFirstInvalidField = () => {

        const firstInvalid =
            document.querySelector(
                [
                    ".form-control.is-invalid",
                    ".form-select.is-invalid",
                    "[aria-invalid='true']"
                ].join(",")
            );


        if (
            !firstInvalid
        ) {
            return;
        }


        window.requestAnimationFrame(
            () => {

                firstInvalid.focus(
                    {
                        preventScroll: true
                    }
                );

                firstInvalid.scrollIntoView(
                    {
                        behavior: (
                            window.matchMedia(
                                "(prefers-reduced-motion: reduce)"
                            ).matches
                                ? "auto"
                                : "smooth"
                        ),
                        block: "center"
                    }
                );

            }
        );

    };


    /* ========================================================
       ANCRES + FOCUS
    ======================================================== */

    const enhanceHashNavigation = () => {

        document.addEventListener(
            "click",
            (event) => {

                const link =
                    event.target.closest(
                        "a[href^='#']"
                    );


                if (
                    !link
                ) {
                    return;
                }


                const href =
                    link.getAttribute(
                        "href"
                    );


                if (
                    !href
                    || href === "#"
                ) {
                    return;
                }


                const targetId =
                    decodeURIComponent(
                        href.substring(
                            1
                        )
                    );


                const target =
                    document.getElementById(
                        targetId
                    );


                if (
                    !target
                ) {
                    return;
                }


                window.setTimeout(
                    () => {

                        if (
                            !target.hasAttribute(
                                "tabindex"
                            )
                        ) {
                            target.setAttribute(
                                "tabindex",
                                "-1"
                            );
                        }

                        target.focus(
                            {
                                preventScroll: true
                            }
                        );

                    },
                    250
                );

            }
        );

    };


    /* ========================================================
       NAVBAR MOBILE
    ======================================================== */

    const enhanceMobileNavbar = () => {

        const navbar =
            document.getElementById(
                "mainNavbar"
            );


        if (
            !navbar
        ) {
            return;
        }


        navbar
            .querySelectorAll(
                "a.nav-link"
            )
            .forEach(
                (link) => {

                    link.addEventListener(
                        "click",
                        () => {

                            const mobileMode =
                                window.innerWidth
                                < 1200;


                            if (
                                !mobileMode
                                || !navbar.classList.contains(
                                    "show"
                                )
                            ) {
                                return;
                            }


                            if (
                                typeof bootstrap
                                === "undefined"
                                || !bootstrap.Collapse
                            ) {
                                return;
                            }


                            const collapse =
                                bootstrap.Collapse
                                    .getOrCreateInstance(
                                        navbar,
                                        {
                                            toggle: false
                                        }
                                    );


                            collapse.hide();

                        }
                    );

                }
            );

    };


    /* ========================================================
       PRÉVENTION DOUBLE SOUMISSION
    ======================================================== */

    const enhanceProtectedForms = () => {

        document
            .querySelectorAll(
                "form[data-prevent-double-submit]"
            )
            .forEach(
                (form) => {

                    form.addEventListener(
                        "submit",
                        () => {

                            if (
                                form.dataset.submitting
                                === "true"
                            ) {
                                return;
                            }


                            form.dataset.submitting =
                                "true";


                            const submitButtons =
                                form.querySelectorAll(
                                    [
                                        "button[type='submit']",
                                        "input[type='submit']"
                                    ].join(",")
                                );


                            submitButtons.forEach(
                                (button) => {

                                    button.setAttribute(
                                        "aria-disabled",
                                        "true"
                                    );

                                }
                            );

                        }
                    );

                }
            );

    };


    /* ========================================================
       PLOTLY RESPONSIVE
    ======================================================== */

    const resizePlotlyCharts = () => {

        if (
            typeof Plotly
            === "undefined"
            || !Plotly.Plots
            || !Plotly.Plots.resize
        ) {
            return;
        }


        document
            .querySelectorAll(
                ".js-plotly-plot"
            )
            .forEach(
                (chart) => {

                    try {

                        Plotly.Plots.resize(
                            chart
                        );

                    } catch (
                        error
                    ) {

                        /*
                         * Aucun crash UX ne doit être
                         * provoqué par un graphique
                         * temporairement non initialisé.
                         */
                        console.debug(
                            (
                                "PredictAI : "
                                + "redimensionnement Plotly ignoré."
                            ),
                            error
                        );

                    }

                }
            );

    };


    /* ========================================================
       DEBOUNCE
    ======================================================== */

    const debounce = (
        callback,
        delay = 150
    ) => {

        let timer = null;


        return (...args) => {

            window.clearTimeout(
                timer
            );


            timer =
                window.setTimeout(
                    () => {

                        callback(
                            ...args
                        );

                    },
                    delay
                );

        };

    };


    /* ========================================================
       MESSAGES DJANGO
    ======================================================== */

    const announceFlashMessages = () => {

        const messages =
            document.querySelectorAll(
                "[data-pa-flash]"
            );


        if (
            messages.length === 0
        ) {
            return;
        }


        /*
         * Le HTML contient déjà aria-live.
         * Cette annonce JS sert surtout lorsque
         * plusieurs messages sont présents.
         */

        if (
            messages.length > 1
        ) {

            announce(
                (
                    `${messages.length} `
                    + "messages système sont affichés."
                )
            );

        }

    };


    /* ========================================================
       INITIALISATION
    ======================================================== */

    const init = () => {

        enhanceActiveNavigation();

        enhanceResponsiveTables();

        enhanceInvalidFields();

        focusFirstInvalidField();

        enhanceHashNavigation();

        enhanceMobileNavbar();

        enhanceProtectedForms();

        announceFlashMessages();

        resizePlotlyCharts();

    };


    /* ========================================================
       DOM READY
    ======================================================== */

    if (
        document.readyState
        === "loading"
    ) {

        document.addEventListener(
            "DOMContentLoaded",
            init
        );

    } else {

        init();

    }


    /* ========================================================
       RESIZE / ORIENTATION
    ======================================================== */

    const handleResize =
        debounce(
            () => {

                enhanceResponsiveTables();

                resizePlotlyCharts();

            },
            180
        );


    window.addEventListener(
        "resize",
        handleResize,
        {
            passive: true
        }
    );


    window.addEventListener(
        "orientationchange",
        handleResize
    );

})();