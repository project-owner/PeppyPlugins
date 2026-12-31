/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'random' screensaver plugin.
 */
(function () {
  var kit = window.PeppyConfigKit;
  if (!kit || !window.PeppyPluginConfigs) return;

  var React = kit.React;
  var MUI = kit.MaterialUI;
  var Factory = kit.Factory;

  class RandomPluginConfig extends React.Component {
    buildValues() {
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || {};
      return {
        "update.period": parseInt(cfg["update.period"], 10) || 20,
        "savers": cfg["savers"] || ""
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
      var saversStyle = { width: "30rem", marginBottom: "1rem" };

      return e(
        MUI.FormControl,
        { component: "fieldset" },
        Factory.createNumberTextField("update.period", values, this.emitUpdate, "sec", numStyle, classes, labels),
        Factory.createTextField("savers", values, this.emitUpdate, saversStyle, classes, labels)
      );
    }
  }

  window.PeppyPluginConfigs.register("random", RandomPluginConfig);
})();
