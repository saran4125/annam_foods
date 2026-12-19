<?php declare(strict_types=1); namespace Annam;
$title='Website discounts';
$actions='<a class="o-btn o-btn-primary" href="/manage/offers/new/">New discount</a>';
?>
<?php if($offers): ?>
<div class="o-table-wrap"><table class="o-table">
  <thead><tr><th>Offer</th><th>Discount</th><th>Starts</th><th>Ends</th><th>Enabled</th></tr></thead>
  <tbody>
    <?php foreach($offers as $offer): ?>
    <tr>
      <td><a class="o-row-title" href="/manage/offers/<?= e($offer['id']) ?>/"><?= e($offer['name']) ?></a></td>
      <td><?= e(WebsiteOffers::label(['kind'=>$offer['kind'],'value'=>Money::decimal((int)$offer['value_minor'])])) ?></td>
      <td><?= e($offer['starts_on']) ?></td>
      <td><?= e($offer['ends_on']) ?></td>
      <td><form method="post" action="/manage/offers/<?= e($offer['id']) ?>/status/">
        <?= csrf() ?>
        <button class="o-switch <?= $offer['active']?'is-on':'' ?>" type="submit" name="enabled"
                value="<?= $offer['active']?'0':'1' ?>" role="switch" aria-checked="<?= $offer['active']?'true':'false' ?>"
                aria-label="<?= e('Enable '.$offer['name']) ?>"><i></i></button>
      </form></td>
    </tr>
    <?php endforeach; ?>
  </tbody>
</table></div>
<?php else: ?>
<div class="o-empty"><p>No website discounts yet.</p><a class="o-btn o-btn-primary" href="/manage/offers/new/">New discount</a></div>
<?php endif; ?>
