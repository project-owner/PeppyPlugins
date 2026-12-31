/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'pexels' screensaver plugin.
 */
(function () {
  var kit = window.PeppyConfigKit;
  if (!kit || !window.PeppyPluginConfigs) return;

  var React = kit.React;
  var MUI = kit.MaterialUI;
  var Factory = kit.Factory;

  class PexelsPluginConfig extends React.Component {
    buildValues() {
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || {};
      return {
        "update.period": parseInt(cfg["update.period"], 10) || 10,
        "page.size": parseInt(cfg["page.size"], 10) || 12,
        "topics": cfg["topics"] || ""
      };
    }

    emitUpdate = (key, val) => {
      var sections = JSON.parse(JSON.stringify(this.props.sections || {}));
      sections["Plugin Configuration"] = sections["Plugin Configuration"] || {};
      sections["Plugin Configuration"][key] = val;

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
      var topicsStyle = { width: "30rem", marginBottom: "1rem" };

      return e(
        MUI.FormControl,
        { component: "fieldset" },
        Factory.createNumberTextField("update.period", values, this.emitUpdate, "sec", numStyle, classes, labels),
        Factory.createNumberTextField("page.size", values, this.emitUpdate, "", numStyle, classes, labels),
        Factory.createTextField("topics", values, this.emitUpdate, topicsStyle, classes, labels)
      );
    }
  }

  window.PeppyPluginConfigs.register("pexels", PexelsPluginConfig);
})();
