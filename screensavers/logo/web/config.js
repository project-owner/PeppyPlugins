/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'logo' screensaver plugin.
 */
(function () {
  var kit = window.PeppyConfigKit;
  if (!kit || !window.PeppyPluginConfigs) return;

  var React = kit.React;
  var MUI = kit.MaterialUI;
  var Factory = kit.Factory;

  class LogoPluginConfig extends React.Component {
    buildValues() {
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || {};
      return {
        "update.period": parseInt(cfg["update.period"], 10) || 5,
        "vertical.size.percent": parseInt(cfg["vertical.size.percent"], 10) || 30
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

      var style = { width: "16rem", marginBottom: "1rem" };

      return e(
        MUI.FormControl,
        { component: "fieldset" },
        Factory.createNumberTextField("update.period", values, this.emitUpdate, "sec", style, classes, labels),
        Factory.createNumberTextField("vertical.size.percent", values, this.emitUpdate, "percent", style, classes, labels)
      );
    }
  }

  window.PeppyPluginConfigs.register("logo", LogoPluginConfig);
})();
