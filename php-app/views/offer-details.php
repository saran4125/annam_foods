<?php declare(strict_types=1); namespace Annam; ?>
<small class="item-offer">
  <strong><?= e($offer['name']) ?> · <?= e(WebsiteOffers::label($offer)) ?><?php if(isset($offerSaving)): ?> · Save <?= money($offerSaving) ?><?php endif; ?></strong><br>
  Valid <?= e(date('j M Y',strtotime($offer['starts_on']))) ?> to <?= e(date('j M Y',strtotime($offer['ends_on']))) ?>
</small>
