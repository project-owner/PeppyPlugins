/* Copyright 2026 Peppy Player peppy.player@gmail.com
 * Self-contained Config Web UI for the 'horoscope' screensaver plugin.
 */
(function () {
  var kit = window.PeppyConfigKit;
  if (!kit || !window.PeppyPluginConfigs) return;

  var React = kit.React;
  var MUI = kit.MaterialUI;
  var Factory = kit.Factory;

  var COL_1 = ["aries", "taurus", "gemini", "cancer", "leo", "virgo"];
  var COL_2 = ["libra", "scorpio", "sagittarius", "capricorn", "aquarius", "pisces"];

  function toBool(v) {
    if (typeof v === "boolean") return v;
    return String(v || "").trim().toLowerCase() === "true";
  }

  class HoroscopePluginConfig extends React.Component {
    buildValues() {
      var sections = this.props.sections || {};
      var cfg = sections["Plugin Configuration"] || {};
      var zodiac = sections["Zodiac"] || {};

      var vals = {
        "update.period": parseInt(cfg["update.period"], 10) || 16
      };
      COL_1.concat(COL_2).forEach(function (sign) {
        vals[sign] = toBool(zodiac[sign]);
      });
      return vals;
    }

    emitUpdate = (key, val) => {
      var sections = JSON.parse(JSON.stringify(this.props.sections || {}));
      sections["Plugin Configuration"] = sections["Plugin Configuration"] || {};
      sections["Zodiac"] = sections["Zodiac"] || {};

      if (key === "update.period") {
        sections["Plugin Configuration"]["update.period"] = val;
      } else {
        sections["Zodiac"][key] = val ? "True" : "False";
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
      var self = this;

      var style = { width: "12rem", marginBottom: "1rem" };

      return e(
        MUI.FormControl,
        { component: "fieldset" },
        Factory.createNumberTextField("update.period", values, this.emitUpdate, "sec", style, classes, labels),
        e(
          "div",
          { style: { display: "flex", flexDirection: "row", marginTop: "0.5rem" } },
          e(
            "div",
            { style: { display: "flex", flexDirection: "column", marginRight: "3rem" } },
            COL_1.map(function (sign) {
              return Factory.createCheckbox(sign, values, self.emitUpdate, labels);
            })
          ),
          e(
            "div",
            { style: { display: "flex", flexDirection: "column" } },
            COL_2.map(function (sign) {
              return Factory.createCheckbox(sign, values, self.emitUpdate, labels);
            })
          )
        )
      );
    }
  }

  window.PeppyPluginConfigs.register("horoscope", HoroscopePluginConfig);
})();
