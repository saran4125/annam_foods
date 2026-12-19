<?php declare(strict_types=1); namespace Annam;
$offer=$websiteOffers->match($offerItem,Money::parse($offerBase),$offerMeal);
if($offer): ?>
<span class="<?= e($offerClass) ?>"><del><?= money($offerBase) ?></del> <?= money(Money::decimal(Money::parse($offerBase)-$offer['unit_saving'])) ?><br><?php require __DIR__.'/offer-details.php'; ?></span>
<?php else: ?>
<span class="<?= e($offerClass) ?>"><?= money($offerBase) ?></span>
<?php endif; ?>
