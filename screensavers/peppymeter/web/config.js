/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'peppymeter' screensaver plugin.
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

  class PeppymeterPluginConfig extends React.Component {
    constructor(props) {
      super(props);
      this.state = {
        folders: []
      };
    }

    componentDidMount() {
      fetch("/api/peppymeter/folders")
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
        "meter": cfg["meter"] || "random",
        "random.meter.interval": parseInt(cfg["random.meter.interval"], 10) || 10,
        "meter.folder": cfg["meter.folder"] || "",
        "screen.width": parseInt(cfg["screen.width"], 10) || 800,
        "screen.height": parseInt(cfg["screen.height"], 10) || 480,
        "exit.on.touch": toBool(cfg["exit.on.touch"]),
        "stop.player.on.touch": toBool(cfg["stop.player.on.touch"]),
        "use.logging": toBool(cfg["use.logging"]),
        "use.cache": toBool(cfg["use.cache"]),
        "frame.rate": parseInt(cfg["frame.rate"], 10) || 30,
        "web.bgr": cfg["web.bgr"] === undefined ? true : toBool(cfg["web.bgr"])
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
      var currentFolder = values["meter.folder"] || "";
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
        e(MUI.InputLabel, { id: "peppymeter-folder-label" }, labels["meter.folder"] || "Meter Folder"),
        e(
          MUI.Select,
          {
            labelId: "peppymeter-folder-label",
            value: currentFolder,
            label: labels["meter.folder"] || "Meter Folder",
            onChange: (ev) => this.emitUpdate("meter.folder", ev.target.value)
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
        Factory.createTextField("meter", values, this.emitUpdate, textStyle, classes, labels),
        Factory.createNumberTextField("random.meter.interval", values, this.emitUpdate, "sec", numStyle, classes, labels),
        this.renderFolderSelect(values, labels),
        Factory.createNumberTextField("screen.width", values, this.emitUpdate, "px", numStyle, classes, labels),
        Factory.createNumberTextField("screen.height", values, this.emitUpdate, "px", numStyle, classes, labels),
        Factory.createNumberTextField("frame.rate", values, this.emitUpdate, "fps", numStyle, classes, labels),
        Factory.createCheckbox("exit.on.touch", values, this.emitUpdate, labels),
        Factory.createCheckbox("stop.player.on.touch", values, this.emitUpdate, labels),
        Factory.createCheckbox("use.logging", values, this.emitUpdate, labels),
        Factory.createCheckbox("use.cache", values, this.emitUpdate, labels),
        Factory.createCheckbox("web.bgr", values, this.emitUpdate, labels)
      );
    }
  }

  window.PeppyPluginConfigs.register("peppymeter", PeppymeterPluginConfig);
})();
