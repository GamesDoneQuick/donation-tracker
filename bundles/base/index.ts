import $ from './jqueryGlobal';

import 'jquery-ui-dist/jquery-ui.css';

import '../../tracker/static/date.format.js';
import 'bootstrap/dist/js/bootstrap';
import 'jquery-ui-dist/jquery-ui';

$(() => {
  $('.datetime').each(function () {
    const time = new Date(Date.parse($(this).html().trim()));
    $(this).html(time.format('mmmm dS, yyyy, h:MM:ss TT'));
  });
});
