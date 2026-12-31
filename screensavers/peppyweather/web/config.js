/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'peppyweather' screensaver plugin.
 */
(function () {
  var kit = window.PeppyConfigKit;
  if (!kit || !window.PeppyPluginConfigs) return;

  var React = kit.React;
  var MUI = kit.MaterialUI;
  var Factory = kit.Factory;

  class PeppyweatherPluginConfig extends React.Component {
    buildValues() {
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || {};
      return {
        "city": cfg["city"] || "",
        "latitude": cfg["latitude"] || "",
        "longitude": cfg["longitude"] || "",
        "unit": cfg["unit"] || "F",
        "update.period": parseInt(cfg["update.period"], 10) || 10,
        "api.key": cfg["api.key"] || "",
        "weather.update.period": cfg["weather.update.period"] || ""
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

      var textStyle = { width: "20rem", marginBottom: "1rem" };
      var numStyle = { width: "16rem", marginBottom: "1rem" };

      return e(
        MUI.FormControl,
        { component: "fieldset" },
        Factory.createTextField("city", values, this.emitUpdate, textStyle, classes, labels),
        Factory.createTextField("latitude", values, this.emitUpdate, textStyle, classes, labels),
        Factory.createTextField("longitude", values, this.emitUpdate, textStyle, classes, labels),
        Factory.createTextField("unit", values, this.emitUpdate, numStyle, classes, labels),
        Factory.createNumberTextField("update.period", values, this.emitUpdate, "sec", numStyle, classes, labels),
        Factory.createTextField("api.key", values, this.emitUpdate, textStyle, classes, labels),
        Factory.createNumberTextField("weather.update.period", values, this.emitUpdate, "sec", numStyle, classes, labels)
      );
    }
  }

  window.PeppyPluginConfigs.register("peppyweather", PeppyweatherPluginConfig);
})();
