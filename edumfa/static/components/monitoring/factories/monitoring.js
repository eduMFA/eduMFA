myApp.factory("MonitoringFactory", [
  "AuthFactory",
  "$http",
  "monitoringUrl",
  "$q",
  function (AuthFactory, $http, monitoringUrl, $q) {
    /**
         Each service - just like this service factory - is a singleton.
         */
    let cancelers = {};

    function request(cacheKey, url, params) {
      if (cancelers[cacheKey]) {
        cancelers[cacheKey].resolve();
      }
      const canceler = $q.defer();
      cancelers[cacheKey] = canceler;

      return $http
        .get(url, {
          headers: { Authorization: AuthFactory.getAuthToken() },
          params: params,
          timeout: canceler.promise,
        })
        .finally(function () {
          if (cancelers[cacheKey] === canceler) {
            delete cancelers[cacheKey];
          }
        });
    }

    return {
      getStatsKeys: function (callback, errorCallback) {
        request("statskeys", monitoringUrl + "/").then(
          function (response) {
            callback(response.data);
          },
          function (error) {
            const cancelled = error.xhrStatus === "abort";
            if (errorCallback) errorCallback(error, { cancelled: cancelled });
            if (!cancelled) AuthFactory.authError(error.data);
          },
        );
      },

      getMonitored: function (
        stats_key,
        params,
        cacheKey,
        callback,
        errorCallback,
      ) {
        request(cacheKey, monitoringUrl + "/", { ...params, stats_key }).then(
          function (response) {
            callback(response.data);
          },
          function (error) {
            const cancelled = error.xhrStatus === "abort";
            if (errorCallback) errorCallback(error, { cancelled: cancelled });
            if (!cancelled) AuthFactory.authError(error.data);
          },
        );
      },

      cancel: function (cacheKey) {
        const canceler = cancelers[cacheKey];
        if (canceler) {
          delete cancelers[cacheKey];
          canceler.resolve();
        }
      },

      cancelAll: function () {
        Object.keys(cancelers).forEach(function (key) {
          cancelers[key].resolve();
        });
        cancelers = {};
      },
    };
  },
]);

myApp.directive("timelineChart", function () {
  return {
    restrict: "E",
    scope: {
      tokenTimeline: "=",
      showTime: "<",
    },
    template: `
            <div class="chartOuter">
                <div class="chartWrapper">
                    <canvas class="chartCanvas"></canvas>
                </div>
            </div>
        `,
    link: function (scope, element) {
      const root = element[0];
      const outer = root.querySelector(".chartOuter");
      const wrapper = root.querySelector(".chartWrapper");
      const canvas = root.querySelector("canvas");
      function setWidth(datasets) {
        let maxPoints = 0;
        (datasets || []).forEach(function (ds) {
          if (ds.data && ds.data.length > maxPoints) maxPoints = ds.data.length;
        });

        const pxPerPoint = 12;
        const outerWidth = outer.clientWidth;
        const neededWidth = maxPoints * pxPerPoint;
        const dpr = window.devicePixelRatio || 1;
        const browserMax = 30000;
        const maxAllowedWidth = Math.floor(browserMax / dpr);
        const width = Math.max(
          outerWidth,
          Math.min(neededWidth, maxAllowedWidth),
        );

        wrapper.style.width = width + "px";
        canvas.style.width = width + "px";
        canvas.style.height = "400px";

        chart.resize();
        chart.update();
      }
      const chart = new Chart(element.find("canvas")[0], {
        type: "line",
        data: {
          datasets: [],
        },
        options: {
          animation: false,
          parsing: false,
          normalized: true,
          responsive: true,
          maintainAspectRatio: false,
          interaction: {
            mode: "nearest",
            intersect: false,
          },
          plugins: {
            legend: {
              display: false,
            },
          },
          scales: {
            x: {
              type: "time",
              time: {
                tooltipFormat: "dd.MM.yyyy HH:mm:ss",
              },
              ticks: {
                callback: function (value) {
                  const d = new Date(value);
                  const pad = (n) => String(n).padStart(2, "0");
                  const date = `${pad(d.getDate())}.${pad(d.getMonth() + 1)}.${d.getFullYear()}`;
                  if (scope.showTime) {
                    return `${date} ${pad(d.getHours())}:${pad(d.getMinutes())}:${pad(d.getSeconds())}`;
                  }
                  return date;
                },
                autoSkip: true,
              },
            },
            y: { beginAtZero: false, ticks: { precision: 0 } },
          },
        },
      });
      scope.$watch(
        "tokenTimeline",
        function (c) {
          if (!c) return;
          chart.data.datasets = c.data.datasets;
          setWidth(c.data.datasets);
        },
        true,
      );
      scope.$watch("showTime", function () {
        chart.update();
      });
      scope.$on("$destroy", function () {
        chart.destroy();
      });
    },
  };
});
