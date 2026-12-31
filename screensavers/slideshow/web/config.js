/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'slideshow' screensaver plugin.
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

  class SlideshowPluginConfig extends React.Component {
    buildValues() {
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || {};
      return {
        "update.period": parseInt(cfg["update.period"], 10) || 6,
        "slides.folder": cfg["slides.folder"] || "",
        "random": toBool(cfg["random"]),
        "use.cache": toBool(cfg["use.cache"])
      };
    }

    emitUpdate = (key, val) => {
      var sections = JSON.parse(JSON.stringify(this.props.sections || {}));
      sections["Plugin Configuration"] = sections["Plugin Configuration"] || {};
      if (typeof val === "boolean") {
        sections["Plugin Configuration"][key] = val ? "True" : "False";
      } else {
        sections["Plugin Configuration"][key] = val;
      }

      if (this.props.onChange) {
        this.props.onChange(sections);
      }
    };

    render() {
      var e = React.createElement;
      var labels = this.props.labels || {};
      var classes = this.props.classes || {};
      var values = this.buildValues();

      var numStyle = { width: "16rem", marginBottom: "1rem" };
      var folderStyle = { width: "30rem", marginBottom: "1rem" };

      return e(
        MUI.FormControl,
        { component: "fieldset" },
        Factory.createNumberTextField("update.period", values, this.emitUpdate, "sec", numStyle, classes, labels),
        Factory.createTextField("slides.folder", values, this.emitUpdate, folderStyle, classes, labels),
        Factory.createCheckbox("random", values, this.emitUpdate, labels),
        Factory.createCheckbox("use.cache", values, this.emitUpdate, labels)
      );
    }
  }

  window.PeppyPluginConfigs.register("slideshow", SlideshowPluginConfig);
})();
