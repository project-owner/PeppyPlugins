/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'spectrum' screensaver plugin.
 */
(function () {
  var kit = window.PeppyConfigKit;
  if (!kit || !window.PeppyPluginConfigs) return;

  var React = kit.React;
  var MUI = kit.MaterialUI;
  var Factory = kit.Factory;

  function toBool(v) {
    if (typeof v === "boolean") return v;
    return String(v || "").trim().toLowerCase() === "true";
  }

  class SpectrumPluginConfig extends React.Component {
    constructor(props) {
      super(props);
      this.state = {
        folders: []
      };
    }

    componentDidMount() {
      fetch("/api/spectrum/folders")
        .then(function (r) { return r.json(); })
        .then((data) => {
          var list = (data && Array.isArray(data.folders)) ? data.folders : [];
          this.setState({ folders: list });
        })
        .catch(() => {});
    }

    buildValues() {
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || sections["current"] || {};
      return {
        "spectrum": cfg["spectrum"] || "",
        "spectrum.folder": cfg["spectrum.folder"] || "",
        "screen.width": parseInt(cfg["screen.width"], 10) || 800,
        "screen.height": parseInt(cfg["screen.height"], 10) || 480,
        "update.period": parseInt(cfg["update.period"], 10) || 10,
        "max.value": parseInt(cfg["max.value"], 10) || 100,
        "pipe.name": cfg["pipe.name"] || "/home/peppy/myfifosa",
        "size": parseInt(cfg["size"], 10) || 30,
        "update.ui.interval": parseFloat(cfg["update.ui.interval"]) || 0.04,
        "depth": parseInt(cfg["depth"], 10) || 32,
        "exit.on.touch": toBool(cfg["exit.on.touch"]),
        "use.logging": toBool(cfg["use.logging"]),
        "use.test.data": cfg["use.test.data"] || ""
      };
    }

    emitUpdate = (key, val) => {
      var sections = JSON.parse(JSON.stringify(this.props.sections || {}));
      var targetSec = sections["Plugin Configuration"] ? "Plugin Configuration" : "current";
      sections[targetSec] = sections[targetSec] || {};
      if (typeof val === "boolean") {
        sections[targetSec][key] = val ? "True" : "False";
      } else {
        sections[targetSec][key] = val;
      }

      if (this.props.onChange) {
        this.props.onChange(sections);
      }
    };

    renderFolderSelect(values, labels) {
      var e = React.createElement;
      var currentFolder = values["spectrum.folder"] || "";
      var options = this.state.folders.slice();
      if (currentFolder && options.indexOf(currentFolder) === -1) {
        options.unshift(currentFolder);
      }

      var menuItems = [
        e(MUI.MenuItem, { key: "__auto__", value: "" }, labels["auto"] || "Auto")
      ];
      options.forEach(function (folder) {
        menuItems.push(e(MUI.MenuItem, { key: folder, value: folder }, folder));
      });

      return e(
        MUI.FormControl,
        { variant: "outlined", size: "small", style: { width: "16rem", marginBottom: "1rem" } },
        e(MUI.InputLabel, { id: "spectrum-folder-label" }, labels["spectrum.folder"] || "Spectrum Folder"),
        e(
          MUI.Select,
          {
            labelId: "spectrum-folder-label",
            value: currentFolder,
            label: labels["spectrum.folder"] || "Spectrum Folder",
            onChange: (ev) => this.emitUpdate("spectrum.folder", ev.target.value)
          },
          menuItems
        )
      );
    }

    render() {
      var e = React.createElement;
      var labels = this.props.labels || {};
      var classes = this.props.classes || {};
      var values = this.buildValues();

      var textStyle = { width: "22rem", marginBottom: "1rem" };
      var numStyle = { width: "16rem", marginBottom: "1rem" };

      return e(
        MUI.FormControl,
        { component: "fieldset" },
        Factory.createTextField("spectrum", values, this.emitUpdate, textStyle, classes, labels),
        this.renderFolderSelect(values, labels),
        Factory.createNumberTextField("screen.width", values, this.emitUpdate, "px", numStyle, classes, labels),
        Factory.createNumberTextField("screen.height", values, this.emitUpdate, "px", numStyle, classes, labels),
        Factory.createNumberTextField("update.period", values, this.emitUpdate, "sec", numStyle, classes, labels),
        Factory.createNumberTextField("max.value", values, this.emitUpdate, "", numStyle, classes, labels),
        Factory.createTextField("pipe.name", values, this.emitUpdate, textStyle, classes, labels),
        Factory.createNumberTextField("size", values, this.emitUpdate, "", numStyle, classes, labels),
        Factory.createNumberTextField("update.ui.interval", values, this.emitUpdate, "sec", numStyle, classes, labels),
        Factory.createNumberTextField("depth", values, this.emitUpdate, "", numStyle, classes, labels),
        Factory.createTextField("use.test.data", values, this.emitUpdate, numStyle, classes, labels),
        Factory.createCheckbox("exit.on.touch", values, this.emitUpdate, labels),
        Factory.createCheckbox("use.logging", values, this.emitUpdate, labels)
      );
    }
  }

  window.PeppyPluginConfigs.register("spectrum", SpectrumPluginConfig);
})();
