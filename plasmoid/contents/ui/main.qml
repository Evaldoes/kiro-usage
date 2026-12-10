import QtQuick
import QtQuick.Layouts
import org.kde.plasma.plasmoid
import org.kde.plasma.core as PlasmaCore
import org.kde.plasma.components as PlasmaComponents
import org.kde.plasma.plasma5support as P5Support
import org.kde.kirigami as Kirigami

PlasmoidItem {
    id: root

    readonly property string bin: "$HOME/.local/bin/kiro-usage"
    readonly property string planCmd: bin + " --plan --json --notify"
    readonly property string localCmd: bin + " --json --limit 8"
    readonly property string historyCmd: bin + " --history --json --days 30"

    property var plan: null
    property var local: null
    property var history: []

    // paleta no estilo do monitor de memória do Plasma
    readonly property color cUsed: "#2ecc71"
    readonly property color cToday: "#e74c3c"
    readonly property color cProj: "#3498db"
    readonly property color cLimit: Kirigami.Theme.disabledTextColor

    readonly property bool isPt: Qt.locale().name.indexOf("pt") === 0
    function tr(en, pt) { return isPt ? pt : en }

    function planColor() {
        if (!plan || !plan.ok) return Kirigami.Theme.textColor
        if (plan.pct >= 90) return Kirigami.Theme.negativeTextColor
        if (plan.pct >= 70) return Kirigami.Theme.neutralTextColor
        return Kirigami.Theme.textColor
    }

    function contextWarn() {
        if (!local) return false
        return local.sessions.some(function (s) { return s.active && s.context_pct >= 80 })
    }

    function compactText() {
        var t = "Kiro "
        t += (plan && plan.ok) ? plan.used.toFixed(1) + "/" + plan.limit.toFixed(0) : "…"
        if (local && local.active > 0) t += " ●"
        if (contextWarn()) t += " ⚠"
        return t
    }

    Plasmoid.icon: "utilities-system-monitor"
    toolTipMainText: "Kiro Usage"
    toolTipSubText: (plan && plan.ok)
        ? plan.plan + ": " + plan.used.toFixed(2) + tr(" of ", " de ") + plan.limit.toFixed(0)
          + tr(" credits (", " créditos (") + plan.pct.toFixed(1) + "%)\n" + tr("Remaining ", "Restam ")
          + plan.remaining.toFixed(2) + tr(" · resets ", " · renova ") + plan.resets_on
          + (plan.projection !== null
             ? tr("\nProjected: ", "\nProjeção: ") + plan.projection.toFixed(0) + tr(" at reset", " até a renovação") : "")
          + (local ? tr("\nToday (local): ", "\nHoje (local): ") + local.today_credits.toFixed(2) : "")
        : tr("Checking balance…", "Consultando saldo…")

    P5Support.DataSource {
        id: exec
        engine: "executable"
        connectedSources: []
        onNewData: function (source, data) {
            disconnectSource(source)
            try {
                var obj = JSON.parse(data["stdout"])
                if (source === root.planCmd) {
                    root.plan = obj
                    exec.run(root.historyCmd)  // nova consulta gravada: atualiza o gráfico
                } else if (source === root.historyCmd) root.history = obj
                else root.local = obj
            } catch (e) {
                if (source === root.planCmd) root.plan = { ok: false }
            }
        }
        function run(cmd) { connectSource(cmd) }
    }

    Timer { interval: 300000; running: true; repeat: true; triggeredOnStart: true
            onTriggered: exec.run(root.planCmd) }
    Timer { interval: 15000; running: true; repeat: true; triggeredOnStart: true
            onTriggered: exec.run(root.localCmd) }

    compactRepresentation: MouseArea {
        Layout.minimumWidth: row.implicitWidth + Kirigami.Units.smallSpacing * 2
        onClicked: root.expanded = !root.expanded
        RowLayout {
            id: row
            anchors.centerIn: parent
            spacing: Kirigami.Units.smallSpacing
            // mini barra de uso do plano, como os mini gráficos do painel
            Rectangle {
                Layout.preferredWidth: Kirigami.Units.gridUnit * 2.5
                Layout.preferredHeight: Kirigami.Units.gridUnit * 0.6
                color: Qt.rgba(root.cUsed.r, root.cUsed.g, root.cUsed.b, 0.18)
                border.color: Qt.rgba(root.cUsed.r, root.cUsed.g, root.cUsed.b, 0.5)
                radius: 2
                Rectangle {
                    anchors { left: parent.left; top: parent.top; bottom: parent.bottom; margins: 1 }
                    width: (parent.width - 2) * Math.min(1, (root.plan && root.plan.ok) ? root.plan.pct / 100 : 0)
                    color: root.plan && root.plan.ok && root.plan.pct >= 90 ? root.cToday
                         : root.plan && root.plan.ok && root.plan.pct >= 70 ? "#f1c40f" : root.cUsed
                    radius: 1
                }
            }
            PlasmaComponents.Label {
                text: root.compactText()
                color: root.planColor()
            }
        }
    }

    // linha da legenda: quadradinho colorido, rótulo e valor à direita
    component LegendRow: RowLayout {
        property color swatch: "transparent"
        property string label: ""
        property string value: ""
        property color valueColor: Kirigami.Theme.textColor
        Layout.fillWidth: true
        spacing: Kirigami.Units.smallSpacing
        Rectangle {
            Layout.preferredWidth: Kirigami.Units.smallSpacing * 1.5
            Layout.preferredHeight: Kirigami.Units.gridUnit * 0.9
            color: swatch
            visible: swatch.a > 0
        }
        Item { Layout.preferredWidth: Kirigami.Units.smallSpacing * 1.5; visible: swatch.a === 0 }
        PlasmaComponents.Label { text: label; Layout.fillWidth: true }
        PlasmaComponents.Label { text: value; color: valueColor; font.features: { "tnum": 1 } }
    }

    fullRepresentation: ColumnLayout {
        Layout.preferredWidth: Kirigami.Units.gridUnit * 20
        Layout.minimumHeight: implicitHeight
        spacing: Kirigami.Units.smallSpacing

        readonly property bool ok: !!(root.plan && root.plan.ok)

        Kirigami.Heading {
            level: 4
            Layout.alignment: Qt.AlignHCenter
            text: parent.ok ? "Kiro · " + root.plan.plan : "Kiro Usage"
        }

        // gráfico de área: uso acumulado do plano no ciclo (histórico) + linha do limite
        RowLayout {
            Layout.fillWidth: true
            Layout.preferredHeight: Kirigami.Units.gridUnit * 5
            spacing: Kirigami.Units.smallSpacing

            ColumnLayout {
                Layout.fillHeight: true
                spacing: 0
                Repeater {
                    model: 5
                    PlasmaComponents.Label {
                        Layout.fillHeight: true
                        Layout.alignment: Qt.AlignRight
                        verticalAlignment: index === 0 ? Text.AlignTop : index === 4 ? Text.AlignBottom : Text.AlignVCenter
                        font.pointSize: Kirigami.Theme.smallFont.pointSize * 0.85
                        opacity: 0.7
                        text: (chart.maxY * (4 - index) / 4).toFixed(0)
                    }
                }
            }

            Canvas {
                id: chart
                Layout.fillWidth: true
                Layout.fillHeight: true
                readonly property var pts: root.history.map(function (d) { return d.used })
                readonly property real limit: (root.plan && root.plan.ok) ? root.plan.limit : 0
                readonly property real maxY: Math.max(1, Math.max.apply(null, pts.concat([0])) * 1.25)
                onPtsChanged: requestPaint()
                onWidthChanged: requestPaint()
                onHeightChanged: requestPaint()
                onPaint: {
                    var ctx = getContext("2d")
                    ctx.reset()
                    var w = width, h = height
                    // grade
                    ctx.strokeStyle = Qt.rgba(1, 1, 1, 0.08)
                    ctx.lineWidth = 1
                    for (var g = 0; g <= 4; g++) {
                        var gy = Math.round(h * g / 4) + 0.5
                        ctx.beginPath(); ctx.moveTo(0, gy); ctx.lineTo(w, gy); ctx.stroke()
                    }
                    if (pts.length === 0) return
                    var n = pts.length
                    function x(i) { return n === 1 ? w : i * w / (n - 1) }
                    function y(v) { return h - v / maxY * h }
                    // área
                    ctx.beginPath()
                    ctx.moveTo(n === 1 ? 0 : x(0), h)
                    if (n === 1) ctx.lineTo(0, y(pts[0]))
                    for (var i = 0; i < n; i++) ctx.lineTo(x(i), y(pts[i]))
                    ctx.lineTo(w, h)
                    ctx.closePath()
                    ctx.fillStyle = Qt.rgba(root.cUsed.r, root.cUsed.g, root.cUsed.b, 0.25)
                    ctx.fill()
                    // linha
                    ctx.beginPath()
                    ctx.moveTo(n === 1 ? 0 : x(0), y(pts[0]))
                    for (var j = 0; j < n; j++) ctx.lineTo(x(j), y(pts[j]))
                    ctx.strokeStyle = root.cUsed
                    ctx.lineWidth = 1.5
                    ctx.stroke()
                }
                PlasmaComponents.Label {
                    anchors.centerIn: parent
                    visible: root.history.length === 0
                    opacity: 0.6
                    text: root.tr("No history yet", "Sem histórico ainda")
                }
            }
        }

        LegendRow {
            swatch: root.cUsed
            label: root.tr("Credits used", "Créditos usados")
            value: parent.ok ? root.plan.used.toFixed(1) + " (" + root.plan.pct.toFixed(1) + "%)" : "…"
            valueColor: root.planColor()
        }
        LegendRow {
            swatch: root.cToday
            label: root.tr("Spent today", "Gasto hoje")
            // usa o histórico só se o último ponto for de hoje; senão, as sessões locais
            value: {
                var today = Qt.formatDate(new Date(), "yyyy-MM-dd")
                var last = root.history.length ? root.history[root.history.length - 1] : null
                if (last && last.day === today) return last.spent.toFixed(1)
                return root.local ? root.local.today_credits.toFixed(1) : "…"
            }
        }
        LegendRow {
            swatch: root.cProj
            label: root.tr("Projected at reset", "Projeção até a renovação")
            visible: parent.ok && root.plan.projection !== null
            value: visible ? root.plan.projection.toFixed(0) : ""
            valueColor: visible && root.plan.projection > root.plan.limit
                        ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
        }
        LegendRow {
            label: root.tr("Remaining", "Restam")
            value: parent.ok ? root.plan.remaining.toFixed(1) : "…"
        }
        LegendRow {
            label: root.tr("Plan limit", "Limite do plano")
            value: parent.ok ? root.plan.limit.toFixed(0) : "…"
        }
        LegendRow {
            label: root.tr("Resets on", "Renova em")
            value: parent.ok ? (root.isPt ? root.plan.resets_on.split("-").reverse().join("/") : root.plan.resets_on) : "…"
        }
        LegendRow {
            label: root.tr("Overage", "Excedente (overage)")
            visible: parent.ok && root.plan.overages_enabled
            value: visible ? root.plan.overage_credits.toFixed(1) : ""
        }

        Kirigami.Separator { Layout.fillWidth: true; Layout.topMargin: Kirigami.Units.smallSpacing }

        PlasmaComponents.Label {
            text: root.tr("Recent sessions", "Sessões recentes") + (root.local && root.local.active ? " · " + root.local.active + root.tr(" active", " ativa(s)") : "")
            opacity: 0.7
            font.pointSize: Kirigami.Theme.smallFont.pointSize
        }
        Repeater {
            model: root.local ? root.local.sessions.slice(0, 5) : []
            LegendRow {
                swatch: modelData.active ? root.cUsed : "transparent"
                label: (modelData.task !== "-" ? modelData.task + " · " : "") + modelData.repo
                value: modelData.credits.toFixed(1)
                       + (modelData.context_pct >= 80 ? "  ⚠" + modelData.context_pct.toFixed(0) + "%" : "")
                valueColor: modelData.context_pct >= 80 ? Kirigami.Theme.negativeTextColor : Kirigami.Theme.textColor
            }
        }

        PlasmaComponents.ToolButton {
            Layout.alignment: Qt.AlignRight
            icon.name: "view-refresh"
            text: root.tr("Refresh", "Atualizar")
            display: PlasmaComponents.AbstractButton.TextBesideIcon
            onClicked: { exec.run(root.planCmd); exec.run(root.localCmd) }
        }
    }
}
