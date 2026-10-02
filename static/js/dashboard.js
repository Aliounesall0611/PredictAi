document.addEventListener(
    "DOMContentLoaded",
    () => {
        // ==================================================
        // VÉRIFICATION DE PLOTLY
        // ==================================================

        if (typeof Plotly === "undefined") {
            console.error(
                "[PredictAI] Plotly n'est pas disponible."
            );

            return;
        }


        // ==================================================
        // LECTURE JSON DJANGO
        // ==================================================

        function getJsonData(
            elementId
        ) {
            const element = (
                document.getElementById(
                    elementId
                )
            );

            if (!element) {
                return null;
            }

            try {
                return JSON.parse(
                    element.textContent
                );
            } catch (error) {
                console.error(
                    (
                        "[PredictAI] Impossible "
                        + `de lire ${elementId}`
                    ),
                    error
                );

                return null;
            }
        }


        // ==================================================
        // VARIABLES CSS
        // ==================================================

        function getCssVariable(
            variableName,
            fallback
        ) {
            const value = (
                getComputedStyle(
                    document.documentElement
                )
                .getPropertyValue(
                    variableName
                )
                .trim()
            );

            return (
                value
                || fallback
            );
        }


        const bodyColor = (
            getCssVariable(
                "--bs-body-color",
                "#212529"
            )
        );

        const secondaryColor = (
            getCssVariable(
                "--bs-secondary-color",
                "#6c757d"
            )
        );

        const borderColor = (
            getCssVariable(
                "--bs-border-color",
                "#dee2e6"
            )
        );

        const backgroundColor = (
            getCssVariable(
                "--bs-body-bg",
                "#ffffff"
            )
        );


        // ==================================================
        // CONFIGURATION COMMUNE
        // ==================================================

        const commonConfig = {
            responsive: true,

            displaylogo: false,

            scrollZoom: false,

            modeBarButtonsToRemove: [
                "select2d",
                "lasso2d",
                "autoScale2d",
            ],

            toImageButtonOptions: {
                format: "png",

                filename: (
                    "predictai-dashboard"
                ),

                scale: 2,
            },
        };


        // ==================================================
        // LAYOUT COMMUN
        // ==================================================

        function getBaseLayout() {
            return {
                autosize: true,

                margin: {
                    l: 20,
                    r: 20,
                    t: 20,
                    b: 20,
                },

                paper_bgcolor: (
                    "rgba(0,0,0,0)"
                ),

                plot_bgcolor: (
                    "rgba(0,0,0,0)"
                ),

                font: {
                    family: (
                        "system-ui, "
                        + "-apple-system, "
                        + "\"Segoe UI\", "
                        + "sans-serif"
                    ),

                    color: (
                        bodyColor
                    ),
                },

                hoverlabel: {
                    font: {
                        family: (
                            "system-ui, "
                            + "-apple-system, "
                            + "\"Segoe UI\", "
                            + "sans-serif"
                        ),
                    },
                },
            };
        }


        // ==================================================
        // VALEURS POSITIVES
        // ==================================================

        function hasPositiveValues(
            values
        ) {
            if (!Array.isArray(values)) {
                return false;
            }

            return values.some(
                (value) => (
                    Number(value) > 0
                )
            );
        }


        // ==================================================
        // ÉTAT VIDE
        // ==================================================

        function renderEmptyChart(
            elementId,
            message
        ) {
            const element = (
                document.getElementById(
                    elementId
                )
            );

            if (!element) {
                return;
            }


            const layout = {
                ...getBaseLayout(),

                xaxis: {
                    visible: false,
                },

                yaxis: {
                    visible: false,
                },

                annotations: [
                    {
                        text: (
                            message
                        ),

                        showarrow: false,

                        x: 0.5,
                        y: 0.5,

                        xref: "paper",
                        yref: "paper",

                        font: {
                            color: (
                                secondaryColor
                            ),

                            size: 14,
                        },
                    },
                ],
            };


            Plotly.newPlot(
                element,
                [],
                layout,
                commonConfig
            );
        }


        // ==================================================
        // DONUT GÉNÉRIQUE
        // ==================================================

        function renderDonutChart({
            elementId,
            labels,
            values,
            colors,
            hole = 0.65,
        }) {
            const element = (
                document.getElementById(
                    elementId
                )
            );

            if (!element) {
                return;
            }


            if (
                !Array.isArray(labels)
                || !Array.isArray(values)
                || !hasPositiveValues(
                    values
                )
            ) {
                renderEmptyChart(
                    elementId,
                    "Aucune donnée disponible"
                );

                return;
            }


            const trace = {
                type: "pie",

                labels: (
                    labels
                ),

                values: (
                    values
                ),

                hole: (
                    hole
                ),

                sort: false,

                direction: (
                    "clockwise"
                ),

                marker: {
                    colors: (
                        colors
                    ),

                    line: {
                        color: (
                            backgroundColor
                        ),

                        width: 2,
                    },
                },

                textinfo: (
                    "percent"
                ),

                textposition: (
                    "inside"
                ),

                insidetextorientation: (
                    "horizontal"
                ),

                hovertemplate: (
                    "<b>%{label}</b>"
                    + "<br>"
                    + "Nombre : %{value}"
                    + "<br>"
                    + "Part : %{percent}"
                    + "<extra></extra>"
                ),
            };


            const layout = {
                ...getBaseLayout(),

                margin: {
                    l: 10,
                    r: 10,
                    t: 10,
                    b: 55,
                },

                legend: {
                    orientation: (
                        "h"
                    ),

                    x: 0.5,
                    xanchor: (
                        "center"
                    ),

                    y: -0.08,
                    yanchor: (
                        "top"
                    ),

                    font: {
                        size: 12,
                    },
                },

                showlegend: true,
            };


            Plotly.newPlot(
                element,
                [
                    trace
                ],
                layout,
                commonConfig
            );
        }


        // ==================================================
        // ACCESSIBILITÉ COMMUNE
        // ==================================================

        const chartAccessibility = {
            riskChart: (
                "riskChartDescription"
            ),

            predictionDecisionChart: (
                "predictionDecisionChartDescription"
            ),

            activityChart: (
                "activityChartDescription"
            ),

            predictionSourceChart: (
                "predictionSourceChartDescription"
            ),

            batchStatusChart: (
                "batchStatusChartDescription"
            ),

            batchRiskChart: (
                "batchRiskChartDescription"
            ),
        };


        Object.entries(
            chartAccessibility
        ).forEach(
            (
                [
                    chartId,
                    descriptionId,
                ]
            ) => {
                const chartElement = (
                    document.getElementById(
                        chartId
                    )
                );

                if (!chartElement) {
                    return;
                }

                chartElement.classList.add(
                    "dashboard-plot"
                );

                chartElement.setAttribute(
                    "aria-describedby",
                    descriptionId
                );

                if (
                    !chartElement.hasAttribute(
                        "role"
                    )
                ) {
                    chartElement.setAttribute(
                        "role",
                        "img"
                    );
                }
            }
        );


        // ==================================================
        // 1. DISTRIBUTION DU RISQUE
        // ==================================================

        const riskData = (
            getJsonData(
                "risk-chart-data"
            )
        );


        if (
            document.getElementById(
                "riskChart"
            )
        ) {
            if (riskData) {
                renderDonutChart({
                    elementId: (
                        "riskChart"
                    ),

                    labels: (
                        riskData.labels
                    ),

                    values: (
                        riskData.values
                    ),

                    colors: [
                        "#198754",
                        "#ffc107",
                        "#dc3545",
                    ],

                    hole: 0.68,
                });
            } else {
                renderEmptyChart(
                    "riskChart",
                    (
                        "Données de risque "
                        + "indisponibles"
                    )
                );
            }
        }


        // ==================================================
        // 2. DÉCISION DU MODÈLE
        // ==================================================

        const decisionData = (
            getJsonData(
                "prediction-decision-chart-data"
            )
        );


        if (
            document.getElementById(
                "predictionDecisionChart"
            )
        ) {
            if (decisionData) {
                renderDonutChart({
                    elementId: (
                        "predictionDecisionChart"
                    ),

                    labels: (
                        decisionData.labels
                    ),

                    values: (
                        decisionData.values
                    ),

                    colors: [
                        "#dc3545",
                        "#198754",
                    ],

                    hole: 0.68,
                });
            } else {
                renderEmptyChart(
                    "predictionDecisionChart",
                    (
                        "Données de décision "
                        + "indisponibles"
                    )
                );
            }
        }


        // ==================================================
        // 3. ACTIVITÉ TEMPORELLE
        // ==================================================

        const activityElement = (
            document.getElementById(
                "activityChart"
            )
        );

        const activityData = (
            getJsonData(
                "activity-chart-data"
            )
        );


        if (
            activityElement
            && activityData
        ) {
            const totals = (
                activityData.totals
                || []
            );

            const churn = (
                activityData.churn
                || []
            );

            const labels = (
                activityData.labels
                || []
            );


            const totalTrace = {
                type: "scatter",

                mode: (
                    "lines+markers"
                ),

                name: (
                    "Prédictions"
                ),

                x: (
                    labels
                ),

                y: (
                    totals
                ),

                line: {
                    color: (
                        "#0d6efd"
                    ),

                    width: 3,

                    shape: (
                        "spline"
                    ),

                    smoothing: 0.7,
                },

                marker: {
                    color: (
                        "#0d6efd"
                    ),

                    size: 7,
                },

                fill: (
                    "tozeroy"
                ),

                fillcolor: (
                    "rgba(13, 110, 253, 0.10)"
                ),

                hovertemplate: (
                    "<b>%{x}</b>"
                    + "<br>"
                    + "Prédictions : %{y}"
                    + "<extra></extra>"
                ),
            };


            const churnTrace = {
                type: "scatter",

                mode: (
                    "lines+markers"
                ),

                name: (
                    "Départs probables"
                ),

                x: (
                    labels
                ),

                y: (
                    churn
                ),

                line: {
                    color: (
                        "#dc3545"
                    ),

                    width: 3,

                    shape: (
                        "spline"
                    ),

                    smoothing: 0.7,
                },

                marker: {
                    color: (
                        "#dc3545"
                    ),

                    size: 7,
                },

                hovertemplate: (
                    "<b>%{x}</b>"
                    + "<br>"
                    + "Départs probables : %{y}"
                    + "<extra></extra>"
                ),
            };


            const activityLayout = {
                ...getBaseLayout(),

                margin: {
                    l: 45,
                    r: 20,
                    t: 20,
                    b: (
                        labels.length > 30
                            ? 70
                            : 45
                    ),
                },

                hovermode: (
                    "x unified"
                ),

                legend: {
                    orientation: (
                        "h"
                    ),

                    x: 0,
                    xanchor: (
                        "left"
                    ),

                    y: 1.12,
                    yanchor: (
                        "bottom"
                    ),
                },

                xaxis: {
                    showgrid: false,

                    zeroline: false,

                    tickangle: (
                        labels.length > 30
                            ? -45
                            : 0
                    ),

                    tickfont: {
                        color: (
                            secondaryColor
                        ),
                    },

                    automargin: true,
                },

                yaxis: {
                    rangemode: (
                        "tozero"
                    ),

                    fixedrange: false,

                    zeroline: false,

                    gridcolor: (
                        borderColor
                    ),

                    gridwidth: 1,

                    tickfont: {
                        color: (
                            secondaryColor
                        ),
                    },

                    automargin: true,

                    dtick: 1,
                },
            };


            Plotly.newPlot(
                activityElement,
                [
                    totalTrace,
                    churnTrace,
                ],
                activityLayout,
                commonConfig
            );

        } else if (
            activityElement
        ) {
            renderEmptyChart(
                "activityChart",
                (
                    "Données temporelles "
                    + "indisponibles"
                )
            );
        }


        // ==================================================
        // 4. ORIGINE DES PRÉDICTIONS
        // ==================================================

        const sourceData = (
            getJsonData(
                "prediction-source-chart-data"
            )
        );


        if (
            document.getElementById(
                "predictionSourceChart"
            )
        ) {
            if (sourceData) {
                renderDonutChart({
                    elementId: (
                        "predictionSourceChart"
                    ),

                    labels: (
                        sourceData.labels
                    ),

                    values: (
                        sourceData.values
                    ),

                    colors: [
                        "#6c757d",
                        "#0d6efd",
                    ],

                    hole: 0.65,
                });
            } else {
                renderEmptyChart(
                    "predictionSourceChart",
                    (
                        "Données d'origine "
                        + "indisponibles"
                    )
                );
            }
        }


        // ==================================================
        // 5. STATUT DES IMPORTS BATCH
        // ==================================================

        const batchData = (
            getJsonData(
                "batch-status-chart-data"
            )
        );


        if (
            document.getElementById(
                "batchStatusChart"
            )
        ) {
            if (batchData) {
                renderDonutChart({
                    elementId: (
                        "batchStatusChart"
                    ),

                    labels: (
                        batchData.labels
                    ),

                    values: (
                        batchData.values
                    ),

                    colors: [
                        "#198754",
                        "#dc3545",
                        "#6c757d",
                        "#0d6efd",
                    ],

                    hole: 0.65,
                });
            } else {
                renderEmptyChart(
                    "batchStatusChart",
                    (
                        "Données Batch "
                        + "indisponibles"
                    )
                );
            }
        }


        // ==================================================
        // 6. RISQUE DES IMPORTS CSV
        // ==================================================

        const batchRiskData = (
            getJsonData(
                "batch-risk-chart-data"
            )
        );


        if (
            document.getElementById(
                "batchRiskChart"
            )
        ) {
            if (batchRiskData) {
                renderDonutChart({
                    elementId: (
                        "batchRiskChart"
                    ),

                    labels: (
                        batchRiskData.labels
                    ),

                    values: (
                        batchRiskData.values
                    ),

                    colors: [
                        "#198754",
                        "#ffc107",
                        "#dc3545",
                    ],

                    hole: 0.66,
                });
            } else {
                renderEmptyChart(
                    "batchRiskChart",
                    (
                        "Données de risque CSV "
                        + "indisponibles"
                    )
                );
            }
        }


        // ==================================================
        // REDIMENSIONNEMENT RESPONSIVE
        // ==================================================

        const plotlyChartIds = [
            "riskChart",
            "predictionDecisionChart",
            "activityChart",
            "predictionSourceChart",
            "batchStatusChart",
            "batchRiskChart",
        ];


        function resizePlotlyChart(
            element
        ) {
            if (
                !element
                || !element.classList.contains(
                    "js-plotly-plot"
                )
            ) {
                return;
            }

            try {
                Plotly.Plots.resize(
                    element
                );
            } catch (error) {
                console.warn(
                    (
                        "[PredictAI] Impossible "
                        + "de redimensionner "
                        + "un graphique."
                    ),
                    error
                );
            }
        }


        function resizeAllCharts() {
            plotlyChartIds.forEach(
                (elementId) => {
                    const element = (
                        document.getElementById(
                            elementId
                        )
                    );

                    resizePlotlyChart(
                        element
                    );
                }
            );
        }


        // ==================================================
        // RESIZE OBSERVER
        // ==================================================

        if (
            "ResizeObserver"
            in window
        ) {
            const resizeObserver = (
                new ResizeObserver(
                    (entries) => {
                        window.requestAnimationFrame(
                            () => {
                                entries.forEach(
                                    (entry) => {
                                        const chart = (
                                            entry.target
                                                .querySelector(
                                                    ".js-plotly-plot"
                                                )
                                        );

                                        resizePlotlyChart(
                                            chart
                                        );
                                    }
                                );
                            }
                        );
                    }
                )
            );


            plotlyChartIds.forEach(
                (elementId) => {
                    const element = (
                        document.getElementById(
                            elementId
                        )
                    );

                    if (
                        element
                        && element.parentElement
                    ) {
                        resizeObserver.observe(
                            element.parentElement
                        );
                    }
                }
            );

        } else {

            // ==============================================
            // FALLBACK NAVIGATEURS ANCIENS
            // ==============================================

            let resizeTimer = null;


            window.addEventListener(
                "resize",
                () => {
                    window.clearTimeout(
                        resizeTimer
                    );

                    resizeTimer = (
                        window.setTimeout(
                            resizeAllCharts,
                            150
                        )
                    );
                }
            );
        }


        // ==================================================
        // CHANGEMENT D'ORIENTATION MOBILE
        // ==================================================

        window.addEventListener(
            "orientationchange",
            () => {
                window.setTimeout(
                    resizeAllCharts,
                    200
                );
            }
        );


        // ==================================================
        // PREMIER AJUSTEMENT APRÈS RENDU
        // ==================================================

        window.requestAnimationFrame(
            () => {
                window.setTimeout(
                    resizeAllCharts,
                    100
                );
            }
        );
    }
);